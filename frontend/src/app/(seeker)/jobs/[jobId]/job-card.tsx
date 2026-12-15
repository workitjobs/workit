import type { HTMLAttributes, ReactNode } from "react";

import { Card } from "@/components/ui/card";

/** One card of the job (`JobPanel`, ./job-view.tsx): the header's, and each
 *  section's under it. Flat and edged as every card is, the open row's look
 *  in the split view's list, since that row is this job. */
export function JobCard({
  as = "section",
  className,
  children,
  ...props
}: {
  as?: "section" | "div";
  className?: string;
  children: ReactNode;
} & Omit<HTMLAttributes<HTMLElement>, "className" | "children">) {
  return (
    <Card as={as} padding="lg" elevated={false} className={className} {...props}>
      {children}
    </Card>
  );
}
