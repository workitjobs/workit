"""
KAN-298's daily digest: one applicant's best new matches, as one bell
notification and one email, from one computed list -- never scored twice.
Reuses auto apply's own matching and batch-picking rather than a second
implementation (auto-apply/architecture.md, "Match (built)" and "The
batch"): `fetch_recommended` scores every listed job against the
experience bank, `pick_batch` takes the best `BATCH_SIZE` keeping one
posting per company+title. Unlike auto apply's own batch, this never
restricts to Greenhouse: a digest links to WorkIt's own job page, never
`apply_url`, so it needs no ATS-specific knowledge at all.

The one caller is app/scripts/send_job_alerts.py.
"""

import logging
import re
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auto_apply.pipeline import BATCH_SIZE, MIN_MATCH
from app.auto_apply.rules import pick_batch
from app.config import get_settings
from app.models.jobs import Job_Post
from app.models.notification import Notification
from app.queries.jobs.filters import JobFilters
from app.routers.jobs import EmptyBank, fetch_recommended
from app.schemas.auth import AuthenticatedAccount
from app.schemas.jobs import ScoredJob
from app.services.email import send_email
from app.services.notices import is_suppressed

logger = logging.getLogger(__name__)


async def build_digest(db: AsyncSession, account: AuthenticatedAccount) -> list[ScoredJob]:
    """This applicant's best new matches, best first, up to BATCH_SIZE, one
    per company+title. Raises EmptyBank for an account with nothing to
    score against -- the caller skips it, the same way every other
    fetch_recommended caller does."""
    scored = await fetch_recommended(
        db,
        account,
        # Every job with an application at any stage stays out, the same
        # rule auto apply's own batch follows: a digest that kept nagging
        # about a job the student already applied to, skipped or even just
        # saved would train them to ignore it.
        filters=JobFilters(no_application_by=account.id),
        min_match=MIN_MATCH,
        # Every match, not a page: pick_batch drops repeats before it takes
        # BATCH_SIZE, same reasoning auto_apply/pipeline.py's own _matches
        # uses this exact limit for.
        limit=sys.maxsize,
    )
    return pick_batch(scored, BATCH_SIZE)


def _title(count: int) -> str:
    """The digest's heading, in the bell and the email alike: one job is
    one match ("Your 1 Best Match Today"), never "1 Best Matches"."""
    return f"Your {count} Best {'Match' if count == 1 else 'Matches'} Today"


# Band colors copied from frontend/src/app/globals.css's --color-match-* tokens
# (frontend/CLAUDE.md, "A match score is red, orange, yellow or green"), so the
# digest's badge reads the same as the Jobs page's ring.
_MATCH_BANDS = (
    (80, "#139564"),  # excellent
    (65, "#b98600"),  # good
    (40, "#d9620d"),  # fair
)
_MATCH_WEAK = "#c02a3d"


def _match_color(match: int) -> str:
    for floor, color in _MATCH_BANDS:
        if match >= floor:
            return color
    return _MATCH_WEAK


# Only two facts the scraper actually states, as short tags (never an
# "industry" guess: WorkIt stores no such field, see job_alerts.py's module
# docstring note below).
_WORK_STYLE_LABELS = {"remote": "Remote", "hybrid": "Hybrid", "onsite": "On-site"}
_JOB_TYPE_LABELS = {
    "full_time": "Full-Time",
    "part_time": "Part-Time",
    "contract": "Contract",
    "internship": "Internship",
}


# A degree level is the same kind of field WorkIt stores nowhere (KAN-790):
# no column, no migration -- this reads the posting's own description text
# live instead of adding one. Only an explicit "degree"/"pursuing" phrase
# right next to the level counts, so a miss (no tag) is far likelier than a
# wrong one; a posting that just mentions "PhD" in passing (a founder's bio,
# a lab name) gets no tag. Checked highest first: a posting naming several
# levels usually reads "PhD preferred, Master's considered," and the
# strongest ask is the one worth showing.
_DEGREE_LEVELS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PhD", re.compile(r"\b(ph\.?d\.?|doctoral)\s+(degree|candidate|student)s?\b|pursuing\s+(a|your)\s+ph\.?d\b", re.IGNORECASE)),
    ("Master's", re.compile(r"master'?s\s+degree\b|pursuing\s+(a|your)\s+master'?s\b", re.IGNORECASE)),
    ("Bachelor's", re.compile(r"bachelor'?s\s+degree\b|pursuing\s+(a|your)\s+bachelor'?s\b|undergraduate\s+degree\b", re.IGNORECASE)),
)


def _degree_label(description: str | None) -> str | None:
    if not description:
        return None
    for label, pattern in _DEGREE_LEVELS:
        if pattern.search(description):
            return label
    return None


async def _fetch_descriptions(db: AsyncSession, job_ids: list[str]) -> dict[str, str]:
    """The picked batch's own description text, by job id -- fetched once
    here rather than widening LISTING_COLUMNS (what fetch_recommended
    selects for every other caller, Home and the Jobs page included), so
    only the handful of jobs this digest actually emails pays for it."""
    if not job_ids:
        return {}
    rows = (
        await db.execute(select(Job_Post.id, Job_Post.description).where(Job_Post.id.in_(job_ids)))
    ).all()
    return {str(row.id): row.description for row in rows if row.description}


# The student's own photo (KAN-924): a straight-on hand gripping a black
# L-shaped bracket whose two legs plug into the frame's top border, like a
# briefcase handle. Replaces the earlier hand-authored SVG placeholder
# (2026-11-15), now that the real photo is available -- cropped tight to
# the hand and bracket (no forearm, no surrounding white) and the white
# background keyed out to alpha so it reads cleanly against the frame and
# in a dark-mode inbox alike. Checked against a real headless-Chrome
# render, not just reasoned about, before being kept.
_BRIEFCASE_HANDLE = (
    "data:image/png;base64,"
    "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"
    "EWCv84AMhULNH7CiWkeapkVLwqPGV8wsDbXTTjvtk08++aTtc889969ly5YBgC6EEJzVUFk2M26l"
    "FCmlZKdOnex33333S2efffaHWVlZWmZmZpOnnrm5uTKaxWmadtNnn322ISsr6x95eXk651xwztma"
    "9Rtx9X3P4f6bx+PG84ciEvAhLOs34w0akkRScir+9v4v+GnKLJP4ClJK0VlnnRV57LHHrgMQmjZt"
    "2sP5+fngnDNdSni8Xlx42nHw+X2NesM3WvuCMfh0jv821LtShD9fMw6dUxworag+bJfjA9mTlVf7"
    "4eAM48/shytGDEKFL4QyXxjF5dUIh8Ow2WxIS/YixeNAktsOOycEgiFUV1WAwIweGGt4Gd1p6tD/"
    "5/NfYiTRmpM6qRROOXEQjuvWBn5fZbNI/Rhsf1ZrF6aleljRvSBRV1HwKMm09BEjRmjXXXfdC089"
    "9dSfLrjggiqv16tJKVlE11lENz9GdK7rOldKib59+9pvv/32D++44457lVJifyoMTRFkiYh0Xdcy"
    "MzOffuCBB/7Wt29fTSmliEgJzuGrrkL2y+/irn99jhB3we3QENH1mHuyoWSq4E1MwRNv/4S3PvnK"
    "FLBj0YmnuPvuu5/o2bPn7EmTJt04efLkgUSkuHnljxg+BN3aJiIUZ36J0clggseFn+evQd66vdlV"
    "tCHdt3cPXHPuMFRUNX6wqjvil2Aor/ajqqICNgqjQwLHid1ScGrfdhjaPRWdEgWcLAJfdRVKK6oR"
    "jBj2W/sbmiil4HI68Mrnk1FYVALOeC26QzR4XXnuqbBxGeOHNZexcd33qrVk072yspKbPZW43cjH"
    "4el06QDE2LFj3yCi6U899VT2jBkzTisrK0vRNE3abDa/ECLsdrtVt27ddp999tkfXn/99a8HAgFm"
    "+kNSc1MzzOa+dvPNN2d9+umnVa+//vpz06dPhySSnHPBAPwweSa27tqD1x65CX07pCASkUYGACBE"
    "Gh76z9f47NtfYms3SspIcnKy7ZZbbsm99tprnyGiNtdee+2TGzduJM45U1JCaBpuvHgEVCQExKEt"
    "JufGZPD9b6bWcvUBonpXF8GrSZQH0Kya8wpAWCeE9EiNpN04GQfbEJeKkOBxYv6aHcidOKuW43a0"
    "GlJESEtLw2nHd4c/EEJzDcqY2Q+te522ZA9LM3l4Ckcnoj2itYyxq5RSbgDtAUQAVAIIAZAejyf8"
    "n//8J3ZCWipwm0FSl1KKq6666vnNmzevfOKJJ9764YcfulRUVOicc00IjlWr12L8fc/h6rGjkJbk"
    "QTiig8AwbcFKzPttKcTeiaCelJRku+uuuxY//PDDtz3yyCN4/fXX7/v11187ApCcMaErhXEjT8Op"
    "Azqhory8iRu5h0d8TXA7MSNvO5avXmeqvu7Nrs469SSMPbkvKqormv29M9QOUofHc2KoDEhkv/EF"
    "9EjEmOaq+sqvQ/r3RNskN6qbTfmVQGDYXVpVq/5KS0tjWss9uTg/mjSx9tUjysrK4tnZ2WCM+QFs"
    "aujay8rKEhMmTJDNnVntK9COGDFC69Gjxy9ENPyZZ555+b333rtq3bp1kpsThD17ivDKezkNpvAE"
    "owxMTU3V7rrrrplZWVmXMcbKiajDeeedd1txcbESQnCpFLwJibj72jEIB3xxybsiUuA2B76Ztggg"
    "BS44DEEGgtebgMduuRQqEojLzPDgpH48+NenU7Bq3ab6qq81ekcnDugJG6NmU35lACQxrN6YH5Vr"
    "IgAsNTV1R4vysI72gFVDn0oREcvKyuJZWVmciFj0BYCys7P1OAlWsZLWbMYX/u1vf7v6ySeffHLw"
    "4MFCKQWllC6EUDabRtGX3WYjTdOIAKmU0tu1a6fde++9OVlZWecxxkoZY3jrrbfuWrx4cTJjUAAx"
    "IsIt4y/AgM4p8Acjcce7ipmillRj2vyltUxRFRH+ctOVGNQ5Gb5gfK4QHZRj0Z4KfPjdtAZVX6NB"
    "jXGBkwZ0RzjSTMqvZJBdS30hbN6+O8pwV5qmoVOnTitaMmBpx0LAqllyZWdnq+zsbGWWfhRPQQoN"
    "N+O53+8X48ePf2LChAl3nXnmmczj8WhSSh6J6Cz6CkciTNd1RkRi8ODB2v333//W448/fjVjLJKV"
    "laUppdp99913fywtLSXOhVBSoU1GBn53wcmorqqOu1Iw2uB1u1yYvng9ysrKYrZeSikMP/F4/P7C"
    "4SivqIpft+b9cuWMRvvX0xejrKKiQYu/aGuifds26NUpHaFwpFn6zAoEm01DcXkVCgqLYjTSpKQk"
    "9OrVa2FL7hKKYylgtdIgG91DFJdddtm/N2zYsDgnJ+ePK1asOLWgoKBtJBLhNpsNmqbB4/HonTt3"
    "XjJ+/Pj3zj///I/uv/9+9uabb4rbb7890rFjx/+bP39+EgAdII0AXD1uJNolOVFWXhGXAYsDCCmG"
    "76Yt3EvHUQQhNNzzu3HgMgiKGw/tQyTBco4KXwjfT/vtgPSj9hkpSHTZEAqEm43QyxhDdVA39PxN"
    "UmxiYiI6deq0uiV7WFbAaiWZIQAJgPfu3XsugLlE5ATgBWAzhyYEQHe73aXmAIHl5OTwzMxMnYi6"
    "jB079v9KSkqUwWo3jEWvHXMK/L7quLTvilqsrdhaiN9WrI41fRURRp1yIk4b2AnVFRUx265WlV0p"
    "hSSvC9/PycOGrTtMmWq1D645kJ6WEuXTNQ/lhIyAFdal4VZu+mja7XYkJyeHeEsQR4+VpvtRBpWT"
    "kyPMyWeQMVbMGCtgjBUyxvYwxkoDgQDLyckRACg3NxdCCHryySefmTZtWhJjjBjAiAiZF5yFzqku"
    "BE1aRFwK9Dmc+Hb6EuiRiKEyoQhgHH+4ZCSYHm6VjXYy+0OVvjBe++yX/XO2zfPSJiURNo03vyIx"
    "NWz2orUUcdRsujMrDqBVMfmjyo/7ysbM3hdjjEki6jBq1KiLAoEAaUJwKSXatm2D6y88DdW++GS1"
    "EwC7TWBHqR/fT50f414RKQw/8TicPqgrqn1VaI2L+0opJHjdeO7jX7F6Y35sqXl/6JCRbCiJtECW"
    "a6ZbABncMsaYbLGjbvawhBUGWmeZ2NALe0UNBQA2efLkE7Zv3+6J7iMRgDuuvQhd0lwIx2l2paSE"
    "1+3Gj3NWori42NTwMm7Y68aeCTuTrZI4qIjgdtmxclMB3v7i13r2ag0FNwAY0KMT9Eik2fpXBILg"
    "HKWVvloVmcvlQrt27YhbPSwLjY3Vq1cTY4yWL19+dWFhIRiD0k2vxTOH9EKgyeVJcET26FVhQu6k"
    "ObFlPqUIGenpOO24HvAHgk3iw9cc9SDnGv718UQEgoa8zL7iFTO/5k1IRPf2qQhHIs23iUKA0AR2"
    "7i42uX2cTHOXqp49e+ZbActCoyIrK4vn5ubKYDB43HfffZdZXV1NQgjBGEPnDm3RLsWLsK7HZ3al"
    "CB6XEwvXbMea9Ztr3aQnHd8PbZNciOgSrW2LTJcKyYkefPbrIkydt7SOMN+++8y9u3VC+7QEhJvx"
    "b2YgSOLYsL1w7ycAtGnTpgzAprggjk6YMMHqZR0lmD59Ouec4+mnn/7LggUL7AAkKYMoOuaMofA6"
    "OCTFrTMqmM2B/02cazDbGYvptp81tD8YNe/yb2P1rbwuOxav24mn3/m6Qc5VQwoRADCkfw+4bAfu"
    "czVuIsPgC0msWLcFMJbPiTGGzp07r3O73SGLh2WhEasOYowxnYjc48aNOy8UCkETQuhSoke3LvjD"
    "uFPh8/nishxURPC4HPhtfQF+nbUoxv4mIrjdHgwf0B2hUKhVNdujnCtfSOLhVz5DZVX1QTXao/uE"
    "Q/t3B0nZbGa2igguuw1rC0qxZduOaMClpKQk9OnTZ0EgEIBVElpofKlIoNPOnTvbGDZVxqeuuvAs"
    "tE10GOVFnHoNCocL734zHXokBF7Djbpfr27onJGIUERvVeWgkgpejwuf/LIQazZuhRD8gMEqGqhd"
    "bg8G9uhguhc1U8NdEZwOB+av2oRwKBSVSOadOnXCyJEjZ7aoN6AVsHA0Wp5xAFi0aFHfYDCoGeto"
    "igFA17apzTptOuTsymnHii1F+HXWQnMFh2LB6bjeXeC2c7QmvxQig56xq7gS7309NcbUP1ieZJ8e"
    "XdAhrXn7jYwRdOKYv3z93k8AvHv37gUnnHDC/BYNWEeDxZeFhjF//vzupaWlAEBRN5yuHTIQidNm"
    "OykFu9OFLyYvQCgUNE0zTHdSAP17djZkiFtReqVIweNyInfyIhQWl+xzwXlf/atendvCYxfNFqTJ"
    "tPUqqQ5h1fotpsKolEII9O3bd74QosqUJ7NgAY3VcAcAlJeXt/X7/bHPJyclICPJaSqTxp8qg10T"
    "KCgL4MdpC2LTQpgCd2AcPTumQ0rZajYHydRD31lciU9+nm0EoUNMEFKTk8z/hzVbOeiw27Bh+x4U"
    "7imOSTW3adMGgwYNmq6UYllZWVbAstB4aNOmDZlyII6aY3O7zQbBDBXSeLvnlVTweNyYtHANioqL"
    "wU2n42hplJqagg7pyQhH9OaRV2mk7MrtcuL7WctQUFh80NlVzZUYu93WrHYLps8DthWWQSkJjWsE"
    "QGRkZNDo0aPnAaCBAweSVRJaaDTs2bMnqtev1+QwKaXi9nxrnKEyqPDhd9MaLI06tklDRpILESlb"
    "DaFBcAZfMIzvZy4x/45Df+celwMtsWdcUFIJ7G1WsbZt26rOnTvvBoC8vDyyMiwLjQ6HwxGpOf7X"
    "dQkZbWJTfKluej0uTFy4Fus2bKqlXBANuD26dICjJZZ/j2CA4LTbsGZrIfI2bDP8CtWhLxO1TU0w"
    "/mbWfMU5MY5tOwv27ugAcLlc2wCUAsCECROsDMsCmmICHK4ZsJRSZknC4k7zKkwCn0+cYxqS1n9/"
    "PTu2gcYZWsvlSkSw2zQsyNsMXY/EDEEONsORyhiS9Ova3tSjaiZZZAaEdMKWnUUx/hUApKWlbbXb"
    "7T5DgZtZGZaFxkckEqmuG7DiLVwRGU3eTbtKsSxvfdQ4o9aaDgD06toOUo+0GjkZBiCiGOat2HRY"
    "QQMAOnVog25tkxGK6M0i/xzVH9u4qwx56zeDMUAqRU6nk3r06LEuEolgxIgRHBYPykITIVzzyUxE"
    "cZehKEVwOOxYtmEHQsGASWXYe+MSEWx2J3p1ykCklRBGiQCbJlBY7sfqTdtryLQcbLAzy+BO7eB2"
    "NB+lAUoBNhee++AHBAP+mOxQp06d2KmnnjoFAEaOHAmLh2WhqUrCWqWEqWwUf4srXMPspWtr9ayM"
    "fxu3RddO7dAhLRFhXW8VRhNEBKfdjlWbC1BUXFzPxflg9xQ6ZiTDLliz3KO6lEhO9OLrWXmYMmu+"
    "sZhtLHCKYcOGFYwePfpXACxqLmxlWBYaDdGnoKZpVDfDQhwFrahI365SH+YsXlWrBKw5U+vbvRMS"
    "XTboUrWS/pWC0DTMXrYu9uA4VC4UAAzu3QWyGXYIiQCnTaCgMoJ/vfeVYcprDD5Uv3792G233fYI"
    "Y6wiJyeHR/XWrIBloSkyrFoei8FQGP6whNZMT+2DcsRxOjF31RaUlJTsU8xu2MBe4FCtRhhXExzl"
    "gQhmL1kTCwiHQilQREhMSMAJfbsgFGp60wmlJJxuL/7x3g/YtasgKnsjHQ6HlpmZ+f3555//wfjx"
    "40VU6dYqCS00Cfr06VPt9XoZYwxCCISCAbzw0U8QDi9YHOh1MgIU1zBp7vJ65WA0oHHNhhP6djEm"
    "Za2AMKoUwemwY03+Hmzaut2wej8EOkP0EHTu2Bbt0xIR0SWa8s+W0nDVnp23HV9PnGH0EAlERGzk"
    "yJG+7Ozsv4TDYZaTk0N1J7sWLKCRlp8lAIwbN+7XAQMGVBCRICLFOcNPU2bhldwZSExINMqNllxb"
    "sQvsKK7GnMUr6zWmuUkD6NWtM/p0zkAw1Ixqm0dKZ7DbMXPpepCS4IIf4nTR+Bu7d2wLp10cUrP+"
    "sLJwpqA0J17++EeAJDjjUEqp7t278z/+8Y+PMMY2mqWgsgKWhSbTejdddfbccsstT/Ts2ZMppRTA"
    "wDnDKx98iSWbi+FxOVpM+SBqkDpl0VpUVlSYT3aql2mcNWwQEp3CcD9Ga2C3A9UhhekLVx1yOVgT"
    "A7p3hK2JeWe6LpGSnIw3vpmDBUtWGBpdRJIxxi+88MKFl1566avjx48X48ePr5cicmqh2swqCY9O"
    "5ObmyvHjx4trrrnm37fddtuXKSkpGhFJxjj0SBgvf/ozhMMNkGq5GztM+Gzi7Dot9hr8K8Zx1ol9"
    "oUfCcSmHs69ycO32YqzdsLlWOXio2aHb7WjSe1NKhaQEN35dlo8X3skxdcc4lFI0ZMgQds899zxs"
    "PvjQkDM6t9vtljyxhUbFgAEDKBgMsgcffPAPl1566QYiYkSkBOeYOns+Ppz4G5KTEqDrsplXcQhe"
    "twszl2/B6rUbYtbz9dyO27bBoB7tEQy1jv4VkYLD4cCMxWsRiYRj5eChBSsyS2LRpARRh41jT7XE"
    "Iy98YD4QGKSUelJSknbllVd+1L9//2l1G+21Apbb7V4cs7W3YKERkJ2drbKysgRjrOqmm256uE+f"
    "PlwpRWBGyfWv977E5qIAPC67IeHSbM12BcVt+OTHmQCoHreKm8Hp5MH9kJ7gNAwnWsHx5ozBHyFM"
    "XbiyVjl4KLQGqvGzDD/ApiGIOj2JeOKNr7GroCC6NqQYY9rVV1+97tFHH71D13Wek5Ozz1jEy8vL"
    "N+zba9UqCS0cdtCSOTk54pxzzvnqqquu+snj8QilSHLOUV5WhruffR8+ZTcJis3kiON24LcNBZi9"
    "aHlMVbQhHtLoU44DU61DsE8R4LTbsGFnKVav31zLU/BgDCfq3o8JHnejNtzJ1EHUdR1pqSl45YtZ"
    "mDh1FoTgMPayFZ177rmBN954YzxjrMqU9qH97X86rNvLQlM8k/Ly8igUCrG//e1vt40ZM6bMcIxm"
    "SnCOpSvy8OArn8Pu9oJINpMjjguv/m8ipB4xuFcgOBwO2O32vSYIHi8Gdm+PUDNqmR+pWqrD4cBv"
    "q7cgHApCmFlVVNfrYAnuRIDd4UDfrm0QCeuNMhlViqBxQONARmoK/jd9Ff719udRCgOUUrJPnz7i"
    "rrvuupcxtjIrK0urOxVsKGBZTXcLTVYamqPpnbfccsudgwYN4lIaRaAmOCZOnY13flyI1OSkJu1n"
    "6VIiOSkBn01djulzF0WnUgCAM844o1bplJachGSvG7qUrYIvykCQjGNuTAf90MtBZn7voD490LNd"
    "KoKRyBGvIhnTWDvKwwzFQYb/zcjDg8+8BSgdAINSSk9ISNB+//vff3H55Ze/OWLECC07O1s/GIUN"
    "CxaaDJmZmTInJ0eMGzfuk4ceeujp3r17a0opncx+yQvv5GLRxiIkeV2QTbACo4jgtmvYXOTHs//N"
    "Mdc/OIiI+vfvry655JLyYDAIwTkBgNOuxXhIrBUtOy9eua7WilHdgcLBWB2dd9oQuOwMSh25zpjH"
    "5cCiTSW44r4XMeb2v+MvT75mNNkNNrsuhNBuuOGGNY888sjvw+Ewnz59ujxYSSALFpoUV111lTzz"
    "zDO122+//dFbb73184SEBE0pkmAMfr8Pdz39NnZVSTjtWuPzs5SCzeVF9ptfobS0NLr+oYQQ7L77"
    "7ls2Z86cYM2F7eRELxxa69C/UkRwOh1YtmGnuezMYvLOZHoqHmyA4ULD8EE9G4XZLxjglxoefekT"
    "7Ni5C9VVlQAoGkQlA7Trr7++4NVXX72EMeY7UN8qLgKWVRIeUwarGDlypPL7/eyBBx7400UXXbSD"
    "iDgAJThH/rbtuPOf70PZ3BCMGu3a0KVEakoS3vlpEabMmm80es31j0suuWR7UlJSyZdfftnOSEwM"
    "d+pThgyAQzC0CkcvUhCaLVYORqech9S/Mks/l9OB9CQjy2VHeMwTExPwv8m/YdOWLRBCgDEWJejq"
    "Qghx4+9/v/u99947jzG2IScnRxyob2VlWBZasp9V9tRTT90watQoZgr7kRAcvy1biay3voUnMRlE"
    "huDfkQUrhSSPC/PX78Gzb31uLjgjuv7BnnvuuTdeeumlgbquQwjBlJRITUlB5jnDEAj4W4XDszBt"
    "3RfnbaxFZziU6WAUTocddiGOSBnWUF/QsK04gNc//aFWWaoUSbfbrd1+++2b33vvvdGMsVVZWVna"
    "vvhWVsCyEBf9rKysLK179+7THnvssT8NHjyYK6V0IkAIjs++/QXPfDwZyUnJR7RvKBXBZRcoDgD3"
    "P/ceggFf9CaWCQkJ4pZbbnlj/fr12zdt2tQBgA4QIwB/vPYi9GzrRTAc/4J9RICmCRSW+5C/c3cs"
    "k41mTOoQG1FOpxN2TRyRjrtSEh6vF69/OTWmgmG+L5mWlibuueeeX1977bVTGWOrc3JyxME02a2S"
    "0EJLZ1r6iBEjtHPOOeeNu++++8VOnTrZlFIRIkBwjtc+/AKfzViF9ORERHT9sEbpdsEQES78+en3"
    "sHlrfoygSETi0ksv3fXoo4/e//PPP19abPR9mJQKGRkZuOyswaj2+ZqU7d2oEs82G/ILSlBZUVlL"
    "rO9Q7q1ogEtK8MLhsB12D1EpgsflwG8bd+PzH6YYk1jz+eF0OsUf/vCH6U899dQ4xtienJwccaiZ"
    "lZVhWUALGq7KESNGaH/4wx8evP32279PSUmxKaVkdHL415fex7RVO5F2iOs7igiaAODw4I5/fogF"
    "i5ebwYqRUopGjhxJjz/++NWMMV9ZWVlXXddjvKXB/XoiI9mNcES2EjlkgtA0rNlaYLL2a2voHyoS"
    "vS44bJqRpR1eyIKwOfGfz39FOBQy1B+IiIj46NGjS5577rnrGWPhIwlWVsCygJZSdZg+fbpkjMnH"
    "H398/E033TTbZrMJItLBGPw+H/444TXMWlOAlETvQZWHRAQBgs2ViHte/BzT5iyswaaWctCgQeKh"
    "hx66p2/fvrOIKHXPnj2dDA6ScadnpHihsdaT9TMQJHEszttUb4f7kDIs86PLYTePFx30Ko9UClJK"
    "6FLCbhNYsXUPpsxZDMaMhwcRydTUVHbBBRe8zRjbcTg9K6sktBA3Qctswoeef/7566666qoSItIA"
    "KM45qiorcOsT/8bstbuR4HEhsp9Mi8iYmLkTk/HI69/g58kzIYSIsam7d++u3XPPPU+NGzfuFQCY"
    "OnXq2E2bNrUFIEkRA4C+PToDSraKdRyCwb/aXe7D4rz1sZLsUNjpse81PzhsGsRBhispFQQDkr1u"
    "JCclwePxoH3bdpizfCP0SKjmwIL369cPo0aN+omI2MCBA4/4ptesW8cCWphUyhjbVlFRMba8vHzS"
    "Dz/8kMgYU4JzXl1dhf978k18+8rD6JrqRlmlD2CsVslCZKx+JCSnIOudn5Hz3S8mfYGglIp07NjR"
    "9sADD/z7T3/60+NSSk5EjptvvvnRjRs3EuecSSlhdzhx6qAeCDWjDx+OkEXu8rrxy9K1KC4uia26"
    "HEki4LTbDP4V7b9PxRkhJcmLPVUR/DJ3HZat24ade0rQs0sHzF28ssb+ICmn08mHDh26ccCAAQvN"
    "46qsgGXhqAhaSUlJC3bu3Dnu9ttv/+GHH35IJDNolZQU446n38FTd16D47qlm2WbIftAZCREAR2Y"
    "8M7PePezb42elZFZRTp27Gh76KGHPr3vvvvu6t27t3316tXhWbNmjZk9e3Y/M5PjulIYffow9Ouc"
    "hqrKilbRcGcAFDh+nLXUVFjgkEeoL8YF36/qn5QKbqcdYWbDmz/8hg++/hXbduzcX/VEw4YNw2WX"
    "XfZPxljwSHtXLR6wrJLQQl26Q8eOHWdVVFRccMUVV/w8efJkD+dccc748lVrcPEdT+Kc04eie4d0"
    "BEJhSKmMiRZnyNu4HSvy1poLzUawSk9Pt919990/33nnnTfddddd4owzzqC1a9di4sSJl2/dupUY"
    "g5K6zu0OB26/cjRUONgqzFIJhuPP9uIqzFuyupbE86GSRWvC7XLusxrWpUSSx421u6vx8MvvYumK"
    "VTEemBBGo77ORFcBEL17994yatSo9wFj26Ex/n4rw7KAeKE7vPnmm7akpKS5M2fOvKOkpOSjpUuX"
    "RjjnJAQXUg9j0ox5+9WEAudQUkZSUlJsd9xxx68PPPDAZYyxEBFxxliEiOzjx48fGQ6HmaZpQtd1"
    "DD2+Pwb3aAtfVevIrpRUcLndmDtnHSorK6AJfliaYnXJpV6Xy8ywWL21nUSPC0vzy3DLX19FcXEx"
    "NM4BxqBLCakiAIBOnTujuqoK5eXlMakqh8Oxzul0SgCssZSNrSmhhbjB7bffHsnKytJGjhz58Z13"
    "3jnhpJNOsimlhDTGhFLTNGVr4CWEUIpIKillu3btbHfcccekCRMmXBINVrm5uQwAy8/PH7Z+/fqO"
    "AFQ0mzh1cF/YGaG1JPycASHF8PWUhbXmfIcaD2Lfb37o0iG93s9QRHDZbdhaGsbtE/6D4uJiCGEY"
    "n+lSAmAYc+5ovP/GS/j684/RoWOnWhmcUipk/sxGawy2aEkYDAatu9RCvUwLAL/55puzZ8+eve6d"
    "d955Yu7cuQM2bNgAfT9EUqfTicGDB+O66657984777yDMRY0Mys1YsQIjTFGH3300e0bNmzgAHRd"
    "lxoYx9B+3RBpJdrtUhESPU5MWrIRC5atguAc8jA4VzWzq+jHjCQPyPALqZHNEJTmwgMvvIHCPXvM"
    "yStBKYVhQ0/A3x59AKcNHwKb4NhVFtxFRO1qJkGMsUa3jLBKQgtxKkRA/PTTT/+MiL6cPn36Fd9/"
    "//2169at6xsKhTx2uz2olPIb5aIgr9cb7tev3/pLL730vRNOOGHKXXfdBSJijDFlftSJqP155513"
    "SSAQQLQcHDSgD4b27QR/0Ncqdgc5CDoJvPvNdJBSYJoAJB1+dhXtfzGBBLfTdAhisb5VWnIS/vnp"
    "dCxaugJCGNJ5Simcf945eP+15+FyaKioqAAXGrgtkdk0rYFKnVkBy8KxEbRMykMEwGdCiM90XXcA"
    "cAEIJSUlBaI3n5QS//vf/5CVlRVzgorKlUyYMEEA0D/66KOL1qxZkwRAEpEAgPHnnQ6vnaEsAAgR"
    "/844XpcDc1fnY+HSPAhDJqdRfrbT5URygsfI1phBm0hwO7Bo4x68+b/vTBUIBiklBvTvh7de/icE"
    "U6iorIamaQBjcCDYVjSDRCu3SkILiOPpIRGxrKwsTUrJGWMhxlg5YyxQWVmJyspKVFVVwe/3MwAi"
    "JydHGP2pvZT17Oxs4pxj+fLl5xcUFJDp0oLU1FScN7w//P5Aq8iuCAQmbPh04lxIqYOZ9I3DKblq"
    "6mYBQILbhdQkD6SUYGBgICjhxDPvfotwKBgVPITL7ca/n/s7Et0OBENhaJow3xuDTbCGREqVVRJa"
    "wLHGiDcUFQBDE77WaJ5qbopkZmY2TCGSkl911VV9pZRM0wTTdYlhg/qiQ5oXlRXlEHGeXikieJx2"
    "LNu4C5PnLAHnRtBtrGBgt2mwaxxEEkopJHnd+Pm3DZj327KY0axSCn/5v9tx2rAhKCouNjKr6Akw"
    "FR7qRixm4OjJsCxYONTgFX0djBeBKRIIAP127NjRGwAxk23Us0vb1rM7SASu2fDfr6chGAyCM35E"
    "90/0/2WxgYUdGo/K0xAUt+F/P88GQBBCQCmFAf374c83/w5l5eWxYBX9GYyZH+soldZ8wLT6gGXB"
    "QlNj5MiRHAD++9//Xr5hwwabQdiWDACG9u8BXY/E/e6gUgS3y4HF63Zg0pwl4Iwd1mSwwWTB/Nvb"
    "pqfCadcgFcFpt2FTQTkWLFtdS/nhrj/ejGSvx6Qz1PEzJAJMO68GsmMrYFmwcDCYMWOGJCI+c+bM"
    "8UVFRRCcc6UI7du3xwl9OyEQDMV//4oInAu88/U0Q7aFs0arTqKxunfntnDaBHRdwul0Yt7KTQj4"
    "fdA0ASkVOnRoj3NHno6q6mqIOuRaViPVrRv7DXUZspruFiwcCGYDnsrLywevXr16IADFTfGr804/"
    "EW2T4t/ZWUqFRK8LUxZvwMTZi83elWrcPR8A7dJTAGXogOnEMWXBytiOIgCMOOM0tMlIQ0TfhxIr"
    "RSt01uS0BivDsnBUIi8vjwHAl19+ed727dsFAKXrEoxznH/68dDDobgmiyoiOBwadpf78bc3v4CS"
    "stEdRKPZT5f26ZBKwmGzYUdJdcwyTCqj/BszeoQhvXMgTleNUtUMVPpRk2FZsICmVTUFAGzfvr1/"
    "VVVV7Obq0K4d+nTKQDAUOWI7KzSxIgPjGh7+dy7ydxQYze9GvvnJlLvISPYgoks4nXYsXb8dlZUV"
    "BovelI4+eehgBAL7pn8wYxSLkFkxEREJIWC326vN7QRmlYQWLBwEfD4flNprXZWS6IXHZa/1uXgs"
    "BZMSPHjjq5mYOm8JNCGOyJRjn1wsAB6PF2mJHkhdgms2/Ja3GQAgTI7VSUNPQIc2GQhF9mNfzxh0"
    "qRAIxAIWNE2D0+msaOxdQivDsnBUw263q+jNGV05UXFsOqiI4HbasHTDLrz++cTD3hc8WKQkuJHs"
    "dRoJRERhxbottUq9k4edAM0msK/tcCJAEwJl5RUoq6iIfd7hcKB9+/ZBANENBCtgWbBwIHi9XlmT"
    "NxQMRxDWZUw7C3Hnjaqg2Z14/qOf4Pf7TaFCapKS09C04uCMQRMchWV+bNlRYGR5piT1iYMHIbIP"
    "JdYo095ms2HX7kKUlpVFv48lJCSgc+fOm3E0reZYsNDUcLvdvGbvJRzREdFVXEoh6+ZUcM7qnZi1"
    "OM/sI0k0dbNMEcFut2FbYSnKy8oNiy4ipGdkoGfXzgiHIw0er+inhBCoqq42KRgcALjH40GXLl1W"
    "A0BjaLlbGZYFHOWkUQCAzWYL1AxYEV0aO3MMiKcUSxHBoXFU6Rr+/kYulB5pcuVSAAiGIgiFI9A0"
    "DdsKywx2u8m16t6lMzLSU006A9v3T2JAIBiupYXlcDiQlpbmB4Dx48cfHQHLarpbQNOv8wRq3mxK"
    "SbMnxOLKxZmDoLkS8JcXP8Oa9RvAm7h3Fa1wikrKkF9QAofdjo1bDY326PS0Y8f2cNht+1SFqLni"
    "Ew6Ha33NZrOhXbt20ioJLVg4tOuMaveI6Ijs2JvmTUp4EpLw8GtfYdK02dCEaJbBgCFRIzF50Wpw"
    "mwM7i8pq9bf69e4VM5rdnzY8YwyVVdW1PudyueDxeHRYqzkWLOCgeViMMV/NDItAoDiaEkopkZSU"
    "hJe/mIXcH36FEEZm1Rwttiiv6+dZS7C1sAK7i8ti+4sA0KFdm4Oqmxnj2FNUUrPaZA6HIwzA19jv"
    "2ZKXsXC0Q9bz1uMsLjJ8pQhetxNz1+zCy+/lQnAGZWSAhHp+zk1T5TDGsGv3Hnw2cw0qqv21GO4d"
    "O7SDvt/+lRmdGKLmE7FPCSGKAJTUaZlZxFELFg6QwVSbqgGMMQafz4eCUh/cTkc95QG0hN08t+Of"
    "73wDaSpHEBE8Hg9LSEho1qI19/vJKC0rjwVSh8OBTh3aHaDhbnokElBRWVUrNjmdzjIAlfuyFbNK"
    "QgsWauCOO+4gAOjevfuWpKQkxhgjzjn0SBgP/usDbC0NIzXR3WJBS5cSSYkefDs7D0tWrIoawCrG"
    "GK655prVbrc7v6kkWhrqJW/L34Lq6irUoIPA43YdsHxmpt1XeUVldIBAAJCamup3u91UR9Ch9QUs"
    "q9luoTkwfvx4BQBjx46dc8oppxQRkUZEijGGzfnbcONjr2LBxhIkJ3ih67JZGQ5EgMMmsKMsjOfe"
    "+dKo+xiDUoqGDBlCL7zwwh8LCwuLOOegZrphdF2HlHv5aU6nE3a7HeoAjtKMMYTDkRjLPfp2U1JS"
    "9MbeI7SmhBZwNKuTmiYWxffee+8tp59+OpRSxDknzjk2b83HNfc/i5xZa9AmPQWcFKQ0KA81Lfuo"
    "ScpUHQkJiXjpf5Owu7AQXHAopXSn0ykuuuiib1NTU2dxzlNVE9IaDjT5S0lOhtvphJJqnyKHZBrY"
    "RnQd1dU+8742gp7T6axqinvc4mFZwNFsYpGTkyOGDx/+3VNPPXXzsGHDhJSSiEgJzhEJBfHAM//F"
    "m98vhK65kZiYiCSvG5oAQAocBA4CKTOYSbWPlzzoVzgSQUqiF5OWbMEXP02NOtIQEbGzzz67Kjs7"
    "+2Fd11lTl4IHWtlJTPDC4bBDER0wRYo6F8U4ZUZmWGkGXGZNCS1YOISgNWLECG3kyJHvfvvtt9pz"
    "zz335uzZsyGJJGdMKBlB1kvv4u0vOmJgr64YfcrxGHlCL3icTujKyLFcLhscGgcjVSfnYg38k9UZ"
    "i7HabHabhrztZXjwuXehRyIGjUFK2alTJ+2mm27KZoytixrAtlBqCsBYt+GMmQYTbN8jQm503Wtm"
    "U2aWJpsiw9KsktACjn6pZH3EiBHaJZdc8lZ+fv6Whx566N2cnJxOSqmIEMIGImzfsRPbd+zExOlz"
    "kZGRgfTUFEPZgQgpCR60S0tCalICHA67cTNzDqkkIuEIImb/R5fGR8NlxriJFRkfpVJQiqAJgaVr"
    "NmFPURE4Y1AKEoB24YUXLrviiitezsrK4pxzhRY0FItuBKiDItgyKFLQdVmLKgEg3BTvzsqwLBxT"
    "Qatr166/EtHZNpvtp6+//rpXdXU1mV6G0ITgSilWVFSEoqKiJu8VMc5JSYlx48aFXnzxxVtMh2qe"
    "nZ3d0vEqRirdX4IFEBjj0HVZs71DmqbBbreXWhmWBQtHGLSysrI0xtgGIhqVlZX10uTJky/dtGmT"
    "KCwsRMSYaulRzlb07uWMg3HGGBiiXu6G3ShFv4X23uvUkAcq6jLMiYiklDRo0CDbI4888gePx7PY"
    "fG86WngJGwDyt+1AaXkF0hK9CIbD+1Qb5YwhGAzB5/ejphaWx+MpAoARI0awGTNmHB0ZltV0t9Dc"
    "yM7O1rOysjhjbAfn/MpAIDD4iy++uGDZsmVnzJs379yNGzfay8rKTEUHI7WIRCKAOqhe9UFDCIF+"
    "/frh97///VtnnXXWRyNGjNCys7MlWn73Epxz7N69G/c++nd8+Pq/wFmkQYsJIkDTNBSVlqHa56up"
    "QYYuXbr4AGDChAkYNWqUVRJasHAEQUsREWOMMYfDsRzAcofDgWAwOOD9998ftX379pMBZJglGhUU"
    "FDgLCgoywuFwGufcS0R2IYRDShlgjPmklH4hhBRCRADoJkmVOOdKKRUhorCmaWCMKSEE45zLtm3b"
    "hs4+++xvrrzyyjellHz69OmypSaD9VeGFITg+GniJPzjxdfx90fuRmlpWT2HbEMKWWD37j2IhMNR"
    "dVTudrvRuXPnHQBQVFREVklowUIj8LRMMQc+YcIEnp2drRhjqwGsBvBa3WxI13UGwAvAad43NgAh"
    "GM3lEIwcTGLv7iIlJyeTlDK2j6eUwVEiIoTDYbzwwguxGBFPgoLGezVcn1/49xs46cTBGHfOmSiv"
    "qKwTtIxsLEoaZZwTlOJ2u132799/HQDk5eWRxcOyYKHxbk6VnZ2tG+0b4llZWRoAUfMlpRSMMWKM"
    "VTHGihhjBYyxbYyxQsZYGWPMzxgLMsYijDFlvqiiogLV1dUsGAyyQCDAQqEQDwaDPBQKcSISpndi"
    "vB2PqAGqQbInhYeeeBKFJeWw27R6zj2MMWzbWRDrZwFAeno6paamVjTF+7N2CS1YqB+8ZN0XEbGa"
    "r6ysLF73cw29ahDmyczCoi+ZmZkp4/E4nHbaaUwIwYiMLGvb9u148vlXkZiUXE+yWRGwZu366LiB"
    "ACAlJWUngFKzh9W4GVZLWXVbJaGF1lZC1nyZJSQd6NXaAjYRYdy4cQtHjRpVTEQKRCQ4xwcff4b3"
    "//cV2rVpAymN3UshBKp8fmzeug0wlDGIMYZ27dqttdlsPtP5+egIWBYsWEC8qbMqu92OFStW/PLY"
    "Y4/9tVOnTlwqJaN0jTsfeAwv/udtJCYmQEoJTQiUl1cif/uOaLOe3G43unXrtlHXdYwYMaLRgwuP"
    "R/cQCxYstCjSLrnkktevvPLKlZqmaUQkDesvHQ9PeBrvf5KLRK8HmiawbuMmVJSXx/pXSUlJ6NCh"
    "wzJgrxHIUVMSWk13CxbiLsuC1+sVlZWVePHFFy+74oordhORiE4yOed4eMI/sXDJciQlJ2HO/EUx"
    "p2cALD09XQ0ZMmQb0Lj2XlFoVoZlwYKFOlCMMTDGNlVWVl4diUR+/eqrrzSzL8cCwSCeefkNnHX6"
    "qVi6fFWs4c4YE6mpqRWDBg1aDOzVJGvUgGX1sCxYsIAaNAVTHgY33nijMzExccbOnTvHFxcX586c"
    "OZNzzjljjE2bORff//wrdu3eHetfERF16NBhO4DyvetNR0kPy5oSWrAQn4iSQ7du3arfdtttto4d"
    "O3570003/bNt27ZCKSWjJNjH/v4sdu7aDcYYpJR6RkYGHzx48A+MMTlixAiBJtA/bNEpodXDsmAh"
    "/lAzJrz55pv6+PHjxY033vjPyy67bAMAjYgiQgis37gZVdU+EJHudrvt995779YHH3zwdSJi06dP"
    "bxKJHM3KsCxYsNBQhlVDahqMMX9VVdWf/X7/rx9++KHNJJAqIuJer1e7+eab8x555JHzGGO7zD3N"
    "pglYVg/LggUL+8qwAEO1lYiYEGLy7t27x7pcridWrFhxks/nE4mJicHRo0f/OmHChNsZYwWmjn6T"
    "MfitKaEFCxbQkBFFA8virE2bNj95vd6fSktLT965c2dat27ddtpstuXZ2dkwpZ2bdN3o/wGj2Hti"
    "glzbqAAAAABJRU5ErkJggg=="
)


def _job_tags(job: ScoredJob, description: str | None) -> list[str]:
    tags = []
    if job.work_style:
        tags.append(_WORK_STYLE_LABELS.get(job.work_style.value, job.work_style.value))
    if job.job_type:
        tags.append(_JOB_TYPE_LABELS.get(job.job_type.value, job.job_type.value))
    degree = _degree_label(description)
    if degree:
        tags.append(degree)
    return tags[:3]


def _job_row_html(job: ScoredJob, web_url: str, description: str | None) -> str:
    link = f"{web_url}/jobs/{job.id}"
    color = _match_color(job.match)
    logo = (
        f'<img src="{job.logo_url}" width="40" height="40" alt="" '
        f'style="border-radius:8px;display:block;object-fit:contain">'
        if job.logo_url
        else (
            f'<div style="width:40px;height:40px;border-radius:8px;background:#efe9fc;'
            f'color:#6d3fd8;font-size:16px;font-weight:600;text-align:center;line-height:40px">'
            f"{job.company[:1].upper()}</div>"
        )
    )
    tags = "".join(
        f'<span style="display:inline-block;font-size:12px;color:#6b6478;background:#f5f5f5;'
        f'border-radius:999px;padding:2px 10px;margin:4px 6px 0 0">{tag}</span>'
        for tag in _job_tags(job, description)
    )
    return f"""
    <tr>
      <td style="padding:16px 0;border-bottom:1px solid #e5e1f5">
        <table style="width:100%;border-collapse:collapse"><tr>
          <td style="width:40px;vertical-align:top">{logo}</td>
          <td style="padding-left:12px;vertical-align:top">
            <a href="{link}" style="font-size:16px;font-weight:600;color:#1a1625;text-decoration:none">{job.title}</a>
            <div style="font-size:14px;color:#6b6478;margin-top:2px">{job.company}</div>
            <div>{tags}</div>
          </td>
          <td style="width:90px;text-align:right;vertical-align:top">
            <div style="display:inline-block;font-size:13px;font-weight:600;color:{color};
              background:#f5f5f5;border-radius:999px;padding:3px 10px">{job.match}% match</div>
            <div style="margin-top:10px">
              <a href="{link}" style="display:inline-block;font-size:13px;font-weight:600;color:#ffffff;
                background:#6d3fd8;border-radius:999px;padding:6px 16px;text-decoration:none">Apply</a>
            </div>
          </td>
        </tr></table>
      </td>
    </tr>"""


def _digest_html(jobs: list[ScoredJob], web_url: str, descriptions: dict[str, str] | None = None) -> str:
    descriptions = descriptions or {}
    rows = "".join(_job_row_html(job, web_url, descriptions.get(job.id)) for job in jobs)
    content = f"""
      <table style="width:100%;border-collapse:collapse"><tr>
        <td style="vertical-align:middle">
          <h1 style="font-size:20px;color:#1a1625;margin:0">{_title(len(jobs))}</h1>
        </td>
        <td style="width:40px;text-align:right;vertical-align:middle">
          <img src="{web_url}/workit-icon.svg" width="32" height="32" alt="WorkIt">
        </td>
      </tr></table>
      <p style="font-size:13px;color:#9890a3;margin-top:8px">
        This email provides quick summaries of best matched jobs. Reading the full
        description for better insight of the company and position offered is recommended.
      </p>
      <table style="width:100%;border-collapse:collapse;margin-top:8px">{rows}</table>
      <p style="font-size:14px;color:#1a1625;margin-top:28px;text-align:center">
        To look at more job offerings, visit
        <a href="{web_url}/jobs" style="display:inline-block;font-weight:600;color:#ffffff;
          background:#6d3fd8;border-radius:999px;padding:6px 16px;text-decoration:none;margin-left:4px">WorkIt!</a>
      </p>
      <p style="font-size:12px;color:#9890a3;margin-top:24px;text-align:center">
        Turn these off any time in <a href="{web_url}/settings" style="color:#9890a3">Settings</a>.
      </p>"""
    # The briefcase frame: the student's own photo of a hand gripping the
    # case's handle, centered above a thick rounded border so the bracket's
    # two legs read as plugging straight into it. The hand is one small
    # inline image (_BRIEFCASE_HANDLE, a PNG data URI, background keyed to
    # transparent) -- a client that blocks data-URI images shows nothing
    # there, but still draws the plain border below, so the frame itself
    # never breaks. A soft shadow under the card sells the "hand is holding
    # this up" read; it is a plain box-shadow, so a client that ignores it
    # just shows a flat card, never a broken one.
    return f"""
    <table role="presentation" width="504" cellpadding="0" cellspacing="0" style="margin:0 auto">
      <tr><td align="center">
        <img src="{_BRIEFCASE_HANDLE}" width="150" height="130" alt=""
          style="display:block;margin-bottom:-4px;position:relative;z-index:1">
      </td></tr>
      <tr><td>
        <table role="presentation" width="504" cellpadding="0" cellspacing="0"
          style="border:6px solid #6d3fd8;border-radius:20px;box-shadow:0 14px 24px -10px rgba(109,63,216,0.35)">
          <tr><td style="padding:22px 18px;font-family:sans-serif">{content}</td></tr>
        </table>
      </td></tr>
    </table>"""


async def send_job_alert(db: AsyncSession, account: AuthenticatedAccount) -> bool:
    """Builds the digest and, when it isn't empty, writes one Notification
    row and sends one email from it. Returns whether anything went out --
    an empty digest (zero new matches above MIN_MATCH) sends and writes
    nothing, so the bell never shows a hollow "0 matches today"."""
    jobs = await build_digest(db, account)
    if not jobs:
        return False

    web_url = get_settings().web_url.rstrip("/")
    db.add(
        Notification(
            applicant_id=account.id,
            type="job_alert",
            title=_title(len(jobs)),
            body=f"{jobs[0].title} at {jobs[0].company} ({jobs[0].match}% match), and {len(jobs) - 1} more."
            if len(jobs) > 1
            else f"{jobs[0].title} at {jobs[0].company} ({jobs[0].match}% match).",
            data=[
                {"job_id": job.id, "title": job.title, "company": job.company, "match": job.match}
                for job in jobs
            ],
        )
    )
    await db.commit()

    if await is_suppressed(db, account.email):
        # Bounced or complained before (app/services/notices.py): the bell
        # still shows the digest, but no email goes out.
        return True
    descriptions = await _fetch_descriptions(db, [job.id for job in jobs])
    sent = await send_email(
        account.email,
        f"Your {len(jobs)} best job {'match' if len(jobs) == 1 else 'matches'} today",
        _digest_html(jobs, web_url, descriptions),
    )
    if not sent:
        logger.warning("job alert email failed for %s; the bell notification was still written", account.id)
    return True


__all__ = ["EmptyBank", "build_digest", "send_job_alert"]
