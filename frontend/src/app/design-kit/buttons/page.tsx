import {
  ArrowLeftIcon,
  BellIcon,
  CheckIcon,
  CloseIcon,
  EllipsisIcon,
  PencilIcon,
  PlusIcon,
  SearchIcon,
  SparkleIcon,
  TrashIcon,
} from "@/components/icons";
import { SaveButton } from "@/components/save-button";
import { Button, ButtonLink } from "@/components/ui/button";
import { Chip, ChipLink } from "@/components/ui/chip";
import { FilterChip } from "@/components/ui/filter-chip";
import { IconButton } from "@/components/ui/icon-button";
import { SectionLink } from "@/components/ui/section-link";

import {
  BUTTON_ICON_SIZES,
  BUTTON_SIZES,
  BUTTON_VARIANTS,
  CHIP_VARIANTS,
  ICON_BUTTON_VARIANTS,
  SECTIONS,
} from "../data";
import { RemovableChipSpecimen } from "../interactive";
import { ConfirmSpecimen } from "../parts";
import { Group, KitPage, Row } from "../specimen";
import { StateCell, StateCells } from "../states";

export const metadata = { title: SECTIONS.buttons.title };

/**
 * Buttons and chips (KAN-251): the two shapes, each size with its role, the
 * chip's roles, and every state of each (KAN-564). Every specimen is the real component at its real size,
 * with nothing set at the call site, which is the rule the page teaches.
 */
export default function ButtonsPage() {
  return (
    <KitPage {...SECTIONS.buttons}>
      <Group
        title="Button or Chip"
        note="A button acts: it saves, opens, sends or goes somewhere, and it is a rounded rectangle. A chip is a choice made in place, a filter, a toggle or an offered answer, and it is a pill. A badge is a pill too, but it is a label you cannot press. An sm button and a chip are both 36px, so a row of them lines up."
      >
        <Row name="sm <Button> beside a <Chip>" role="One height in one row">
          <Button size="sm">
            <SearchIcon /> Find Jobs
          </Button>
          <Button size="sm" variant="secondary">
            Save
          </Button>
          <Chip pressed>
            <CheckIcon /> Remote
          </Chip>
          <Chip>Internship</Chip>
        </Row>
      </Group>

      <Group
        title="Four Looks"
        note="Pick the look by what the button does (KAN-1138). A view has at most one filled button. Violet text is a link, never a button. There are no others: the type check refuses the names left out."
      >
        {BUTTON_VARIANTS.map(({ variant, note }) => (
          <Row key={variant} name={`variant="${variant}"`} role={note}>
            <Button variant={variant}>Apply Now</Button>
          </Row>
        ))}
      </Group>

      <Group
        title="On the Inverted Surface"
        note="A toast's buttons and cross (KAN-217): light on bg-inverse, never on a light page."
      >
        <Row name='variant="inverse"' role="A toast's action: View, Undo">
          <div className="bg-inverse rounded-card flex items-center gap-2 p-3">
            <Button variant="inverse">View</Button>
            <Button variant="inverse">Undo</Button>
            <IconButton label="Close" variant="inverse" className="size-7">
              <BellIcon className="size-4" />
            </IconButton>
          </div>
        </Row>
      </Group>

      <Group
        title="Button States"
        note="Hover and Focus are forced from the app's own stylesheet, so each is what the pointer or the Tab key draws. A disabled filled button (default, destructive) turns grey with ink-subtle text; the bordered and text-only ones fade to half. Busy is disabled with a label that says what is happening (Saving…), and there is no spinner."
      >
        {BUTTON_VARIANTS.map(({ variant }) => (
          <Row key={variant} name={`variant="${variant}"`}>
            <StateCells>
              <StateCell label="Rest">
                <Button variant={variant}>Save</Button>
              </StateCell>
              <StateCell label="Hover" state="hover">
                <Button variant={variant}>Save</Button>
              </StateCell>
              <StateCell label="Focus" state="focus">
                <Button variant={variant}>Save</Button>
              </StateCell>
              <StateCell label="Disabled">
                <Button variant={variant} disabled>
                  Save
                </Button>
              </StateCell>
              <StateCell label="Busy">
                <Button variant={variant} disabled>
                  Saving…
                </Button>
              </StateCell>
            </StateCells>
          </Row>
        ))}
      </Group>

      <Group
        title="Three Heights"
        note="Pass no size: a button is 36px. The other two answer where it sits, never how big it should look. Every look at a height is the same box, a text-only one included. An icon with no size class is 16px (14px at inline)."
      >
        {BUTTON_SIZES.map(({ size, note }) => (
          <Row key={size} name={`size="${size}"`} role={note}>
            {/* inline has no box, so only the text look wears it. */}
            {size === "inline" ? (
              <Button variant="ghost">
                <PlusIcon /> Add
              </Button>
            ) : (
              <>
                <Button size={size}>Apply Now</Button>
                <Button size={size} variant="secondary">
                  <SparkleIcon /> Ask Scout
                </Button>
                <Button size={size} variant="ghost">
                  Skip
                </Button>
              </>
            )}
          </Row>
        ))}
      </Group>

      <Group
        title="Chips"
        note="Two sizes: default 36px with 13px type, and lg 42px with 16px type for a screen whose question the chips are (onboarding). A 14px glyph in both. A chip's colour comes from its role; only a stage filter paints its own pressed tint, since a stage owns its colour."
      >
        {CHIP_VARIANTS.map(({ variant, pressed, note }) => (
          <Row
            key={`${variant}-${pressed}`}
            name={`<Chip variant="${variant}"${pressed ? " pressed" : ""}>`}
            role={note}
          >
            <Chip variant={variant} pressed={pressed}>
              {pressed && <CheckIcon />}
              {variant === "suggestion" && <PlusIcon />}
              {variant === "primary" ? "Use This" : variant === "suggestion" ? "Python" : "Remote"}
            </Chip>
          </Row>
        ))}
        <Row name='<Chip size="lg">' role="42px, 16px type: onboarding's answers">
          <Chip size="lg" pressed>
            <CheckIcon /> $35+/hr
          </Chip>
          <Chip size="lg">$45+/hr</Chip>
        </Row>
        <Row name="<ChipLink pressed>" role="A filter kept in the URL; says it is on in words">
          <ChipLink href="/design-kit/buttons" pressed>
            Interviewing
          </ChipLink>
          <ChipLink href="/design-kit/buttons">Offer</ChipLink>
        </Row>
        <Row
          name="<RemovableChip>"
          role="A picked value with a cross: the place, role and season picks"
        >
          <RemovableChipSpecimen />
        </Row>
        <Row name="<FilterChip>" role="A facet with a menu behind it, then a cross once applied">
          <FilterChip label="Remote" active />
          <FilterChip label="Full-Time" />
        </Row>
      </Group>

      <Group
        title="Chip States"
        note="A chip has no busy state: a choice made in place takes effect at once. Disabled fades to half."
      >
        {CHIP_VARIANTS.map(({ variant, pressed }) => {
          const chip = (disabled?: boolean) => (
            <Chip variant={variant} pressed={pressed} disabled={disabled}>
              {variant === "primary" ? "Use This" : variant === "suggestion" ? "Python" : "Remote"}
            </Chip>
          );
          return (
            <Row
              key={`${variant}-${pressed}`}
              name={`<Chip variant="${variant}"${pressed ? " pressed" : ""}>`}
            >
              <StateCells>
                <StateCell label="Rest">{chip()}</StateCell>
                <StateCell label="Hover" state="hover">
                  {chip()}
                </StateCell>
                <StateCell label="Focus" state="focus">
                  {chip()}
                </StateCell>
                <StateCell label="Disabled">{chip(true)}</StateCell>
              </StateCells>
            </Row>
          );
        })}
      </Group>

      <Group
        title="IconButton States"
        note="A glyph you can click is ink at rest; quiet turns brand on hover. Disabled fades to half."
      >
        {ICON_BUTTON_VARIANTS.map(({ variant, className, label }) => {
          const button = (disabled?: boolean) => (
            <IconButton label={label} variant={variant} className={className} disabled={disabled}>
              {variant === "brand" ? (
                <PencilIcon className="size-3.5" />
              ) : (
                <BellIcon className="size-4" />
              )}
            </IconButton>
          );
          return (
            <Row key={variant} name={`<IconButton variant="${variant}">`}>
              <StateCells>
                <StateCell label="Rest">{button()}</StateCell>
                <StateCell label="Hover" state="hover">
                  {button()}
                </StateCell>
                <StateCell label="Focus" state="focus">
                  {button()}
                </StateCell>
                <StateCell label="Disabled">{button(true)}</StateCell>
              </StateCells>
            </Row>
          );
        })}
      </Group>

      <Group
        title="IconButton Places"
        note="Where a bare glyph button sits sets its size: place, never a size class. Both are 32px and round with a grey disc on hover; a heading's glyph is 20px, every other one 16px. The job card's Save and ⋯ (glyph) and a chip's own glyphs are the only exceptions."
      >
        <Row
          name={'<IconButton place="heading">'}
          role="A card's or a section's own action at its heading's end: Experiences' Add, Edit and ⋯, and Application Info's cards"
        >
          <IconButton place="heading" label="Add">
            <PlusIcon />
          </IconButton>
          <IconButton place="heading" label="Edit">
            <PencilIcon />
          </IconButton>
          <IconButton place="heading" label="More actions">
            <EllipsisIcon />
          </IconButton>
        </Row>
        <Row
          name={'<IconButton place="row">'}
          role="Everything else: a row's actions, a panel's or dialog's Close and Back, Undo, a filter's Clear"
        >
          <IconButton place="row" label="Back" tooltip={false}>
            <ArrowLeftIcon />
          </IconButton>
          <IconButton place="row" label="Edit">
            <PencilIcon />
          </IconButton>
          <IconButton place="row" label="Delete" tooltip={false}>
            <TrashIcon />
          </IconButton>
          <IconButton place="row" label="More actions" tooltip={false}>
            <EllipsisIcon />
          </IconButton>
          <IconButton place="row" label="Close" tooltip={false}>
            <CloseIcon />
          </IconButton>
        </Row>
        <Row name="Hover" role="Both places on hover">
          <StateCells>
            <StateCell label="heading" state="hover">
              <IconButton place="heading" label="Edit">
                <PencilIcon />
              </IconButton>
            </StateCell>
            <StateCell label="row" state="hover">
              <IconButton place="row" label="Edit">
                <PencilIcon />
              </IconButton>
            </StateCell>
          </StateCells>
        </Row>
      </Group>

      <Group
        title="Icon Sizes"
        note="Square, for shadcn components that ask for them. A bare glyph in WorkIt's own chrome is IconButton, under Display."
      >
        {BUTTON_ICON_SIZES.map((size) => (
          <Row key={size} name={`size="${size}"`}>
            <Button size={size} aria-label="More">
              <EllipsisIcon className="size-4" />
            </Button>
          </Row>
        ))}
      </Group>

      <Group
        title="Before a Delete"
        note="Every question asked before a delete answers with one pair, whatever its shape: a dialog (DeleteDialog), a popover (DeleteResumeConfirm), a bar across a dialog's foot (ConfirmBar) or Settings' Delete Account. Keep It comes first and the red button last, so the safe answer is always on the left and takes a dialog's first focus. The way out always says Keep It; the red button names what it does to what. Discard Your Changes? alone says Keep Editing."
      >
        <Row
          name="<ConfirmButtons>"
          role="In a dialog, a popover, a bar or a Settings step: Keep It, then the red act"
        >
          <ConfirmSpecimen act="Delete Resumes" />
        </Row>
        <Row name={'<ConfirmButtons keep="Keep Editing">'} role="Discard Your Changes? only">
          <ConfirmSpecimen keep="Keep Editing" act="Discard Changes" />
        </Row>
        <Row
          name="<ConfirmButtons busy>"
          role="While the delete runs: both held, so no second press"
        >
          <ConfirmSpecimen busy act="Delete Entry" />
        </Row>
      </Group>

      <Group title="As a Link" note="Navigation stays an anchor rather than becoming a button.">
        <Row name="<ButtonLink>" role="Renders a Next <Link> with button styling">
          <ButtonLink href="/jobs">Browse Jobs</ButtonLink>
        </Row>
        <Row
          name="<SectionLink>"
          role="An open section's one way onward, at the top right of its heading"
        >
          <SectionLink href="/design-kit/buttons" label="View All Applicants">
            View All
          </SectionLink>
        </Row>
      </Group>

      <Group title="On a Job">
        <Row
          name="<SaveButton>"
          role="The one Save control on every job surface, unsaved then saved"
        >
          <SaveButton title="Software Engineer, New Grad" />
          <SaveButton title="Software Engineer, New Grad" saved />
        </Row>
      </Group>
    </KitPage>
  );
}
