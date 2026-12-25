"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";

import { ApplyDialog } from "../../jobs/apply-button";

/** I Already Applied, beside a saved job's apply buttons (KAN-1162): "Did
 *  You Apply?" for a student who applied somewhere else. It was only in the
 *  job's ⋯, and on this page it is the likeliest next step after applying
 *  itself. */
export function AlreadyApplied({ jobId, title }: { jobId: string; title: string }) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => setAsking(true)}>
        I Already Applied
      </Button>
      <ApplyDialog
        jobId={jobId}
        title={title}
        open={asking}
        onOpenChange={setAsking}
        onApplied={() => {
          setAsking(false);
          router.refresh();
        }}
      />
    </>
  );
}
