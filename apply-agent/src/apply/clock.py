"""The live Clock."""

import time
from collections.abc import Callable
from datetime import datetime

# A Mac asleep doesn't count down time.sleep, so sleep in short steps and
# check the wall clock after each.
STEP_SECONDS = 60
LOOK_SECONDS = 0.5  # the step of a sleep that can end early, between looks at whether it has


class SystemClock:
    def now(self) -> datetime:
        return datetime.now()

    def sleep_until(self, when: datetime, ended: Callable[[], bool] | None = None) -> None:
        step = STEP_SECONDS if ended is None else LOOK_SECONDS
        while (left := (when - datetime.now()).total_seconds()) > 0 and not (ended and ended()):
            time.sleep(min(left, step))
