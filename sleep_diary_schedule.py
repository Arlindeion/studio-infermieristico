"""Calendar dates for an individual sleep diary, independent of delivery and storage.

Callers supply Rome-local dates. Contract and WhatsApp deadlines are separate.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class DiarySchedule:
    reminders: tuple[date, ...]
    suspend_on: date
    close_on: date

    @classmethod
    def from_questionnaire(cls, submitted_on: date):
        """Standard schedule only, never infer a missing questionnaire date."""
        return cls(
            reminders=tuple(submitted_on + timedelta(days=n) for n in (60, 70)),
            suspend_on=submitted_on + timedelta(days=75),
            close_on=submitted_on + timedelta(days=105),
        )

    @classmethod
    def with_deadline(cls, suspend_on: date):
        """Explicit deadline for a short consultation, extension or imported diary."""
        return cls((), suspend_on, suspend_on + timedelta(days=30))

    def closure_notice(self, *, days_before: int) -> date:
        if not 0 < days_before < (self.close_on - self.suspend_on).days:
            raise ValueError('Notice must fall within the suspension period')
        return self.close_on - timedelta(days=days_before)


@dataclass(frozen=True)
class DiaryRetention:
    """Compute only for a closed diary, using its most recent closure."""

    closed_on: date

    def can_reopen(self, on: date) -> bool:
        return self.closed_on <= on <= self.closed_on + timedelta(days=30)

    @property
    def delete_on(self) -> date:
        year_delta, month_index = divmod(self.closed_on.month - 1 + 6, 12)
        year, month = self.closed_on.year + year_delta, month_index + 1
        day = min(self.closed_on.day, monthrange(year, month)[1])
        return date(year, month, day)

    @property
    def deletion_notice_on(self) -> date:
        return self.delete_on - timedelta(days=15)
