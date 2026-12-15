import { ChatCircleTextIcon as ChatCircleText } from "@phosphor-icons/react/ssr";

import type { QuestionKey } from "@/lib/autofill-answers";

import {
  AuthorizationIcon,
  CitizenshipIcon,
  ClearanceIcon,
  DisabilityIcon,
  GenderIcon,
  HispanicLatinoIcon,
  RaceIcon,
  VeteranIcon,
  VisaIcon,
  type IconProps,
} from "../shared-ui/icons.tsx";

// The icons, shared with WorkIt Auto Apply's window (KAN-944, ../shared-ui/icons.tsx), and here the website's own map
// from an answer bank question to its glyph, which reads the website's question keys (docs/shared_ui.md, 2.5).
export * from "../shared-ui/icons.tsx";

const ANSWER_ICON: Record<QuestionKey, typeof AuthorizationIcon> = {
  work_authorized_us: AuthorizationIcon,
  needs_sponsorship: VisaIcon,
  work_authorization_status: CitizenshipIcon,
  security_clearance: ClearanceIcon,
  gender: GenderIcon,
  hispanic_latino: HispanicLatinoIcon,
  race: RaceIcon,
  veteran_status: VeteranIcon,
  disability_status: DisabilityIcon,
  sexual_orientation: GenderIcon,
  transgender: GenderIcon,
  pronouns: ({ className }: IconProps) => <ChatCircleText aria-hidden className={className} />,
};

/** An application question's glyph, by its key in the answer bank
 *  (lib/autofill-answers): onboarding's Profile step and My Profile's
 *  Application Questions draw the same one. Moved here from onboarding when
 *  My Profile became the second route to want them (KAN-269). */
export function answerIcon(key: QuestionKey) {
  return ANSWER_ICON[key];
}
