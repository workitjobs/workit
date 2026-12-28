import { SignatureIcon } from "@phosphor-icons/react/ssr";

import { ArrowLeftIcon } from "@/components/icons";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../../gutter";

/** /cover-letters/[jobId] for a job with no letter of the student's, inside
 *  the shell, as an application's page does it. */
export default function CoverLetterNotFound() {
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <EmptyState
        Icon={SignatureIcon}
        title="This Cover Letter Isn't Here"
        action={
          <ButtonLink href="/cover-letters" variant="secondary" size="sm">
            <ArrowLeftIcon className="size-3.5" />
            Back to Cover Letters
          </ButtonLink>
        }
      >
        You don&apos;t have a cover letter for this job.
      </EmptyState>
    </div>
  );
}
