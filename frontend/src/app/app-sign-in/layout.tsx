import { AuthFrame } from "@/components/auth-frame";

/** The auth screens' frame (components/auth-frame.tsx) round WorkIt Auto
 *  Apply's Connect page, a sign-in step, with no scene: the step in the
 *  grid's middle cell, since the app's window beside it draws the same four
 *  cells (KAN-934). */
export default function AppSignInLayout({ children }: LayoutProps<"/app-sign-in">) {
  return <AuthFrame scene={false}>{children}</AuthFrame>;
}
