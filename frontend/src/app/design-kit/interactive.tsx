"use client";

import { FileArrowUpIcon, GearIcon, NotePencilIcon } from "@phosphor-icons/react/ssr";
import { useEffect, useState } from "react";

import { AccountMenu, type AccountMenuItem } from "@/components/account-menu";
import { Avatar } from "@/components/avatar";
import { DateField } from "@/components/date-field";
import { MonthField } from "@/components/month-field";
import { ResumeUpload } from "@/components/resume-upload";
import { ChoiceCard } from "@/components/ui/choice-card";
import { SuggestField } from "@/components/ui/suggest-field";
import { suggestDegrees } from "@/lib/degrees";
import { ChoiceTile } from "@/components/ui/choice-tile";
import { ConfirmButtons } from "@/components/ui/confirm-buttons";
import { RemovableChip } from "@/components/ui/chip";
import { RadioRow } from "@/components/ui/radio-row";
import { SegmentedToggle } from "@/components/ui/segmented-control";
import { StepsDialog } from "@/components/steps-dialog";
import { useShallowParams } from "@/components/shallow-routing";
import { TabLinks } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/shadcn/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/shadcn/dropdown-menu";
import { Switch } from "@/components/shadcn/switch";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { useToast } from "@/components/ui/toast";
import { NotificationsBell } from "@/shared-ui/notifications-bell";
import { notificationItems, type NotificationResponse } from "@/shared-ui/notification-items";
import { STAGE_COLOR, STAGE_ICON, STAGE_LABEL } from "@/app/(seeker)/stage-colors";

/**
 * The kit's specimens that hold state or take a function, which a server page
 * cannot pass: the two vendored components, shown doing the thing they were
 * pulled in for, then the WorkIt controls and menus built on them.
 *
 * The two vendored ones are not styled here. They look like WorkIt because globals.css maps
 * shadcn's role names onto WorkIt's tokens — --popover is --color-panel, the
 * highlighted row's --accent is --color-hover — and because both compose
 * against the one Button, which answers to shadcn's variant names.
 *
 * `render` is Base UI's composition prop: it hands the trigger's behaviour and
 * accessibility wiring to an element you supply, rather than wrapping it.
 */

export function DialogSpecimen() {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button variant="secondary">Withdraw Application</Button>} />
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Withdraw This Application?</DialogTitle>
          <DialogDescription>
            Northwind will no longer see your profile for this role. You can apply again later.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <ConfirmButtons
            act="Withdraw"
            onKeep={() => setOpen(false)}
            onAct={() => setOpen(false)}
          />
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

const KIT_STEPS = {
  reading: "Reading your experience bank",
  checking: "Checking your resumes for a copy",
  saving: "Saving your new resume",
  opening: "Opening your resume",
} as const;
type KitStep = keyof typeof KIT_STEPS;

/** The steps dialog (KAN-444) walking through Generate's steps on a timer,
 *  then closing: the app moves it by what the API streams, never a timer. */
export function StepsDialogSpecimen() {
  const [at, setAt] = useState<KitStep | null>(null);
  useEffect(() => {
    if (at === null) return;
    const keys = Object.keys(KIT_STEPS) as KitStep[];
    const next = keys[keys.indexOf(at) + 1] ?? null;
    const timer = setTimeout(() => setAt(next), 900);
    return () => clearTimeout(timer);
  }, [at]);
  return (
    <>
      <Button variant="secondary" onClick={() => setAt("reading")}>
        Show the Steps
      </Button>
      <StepsDialog
        open={at !== null}
        title="Generating Your Resume"
        art={<div aria-hidden className="bg-brand-tint h-24" />}
        steps={KIT_STEPS}
        at={at ?? "reading"}
      />
    </>
  );
}

/** An on/off setting (Settings' Notifications draws them, KAN-326): on, off,
 *  and disabled. */
export function SwitchSpecimen() {
  const [on, setOn] = useState(true);
  return (
    <div className="flex items-center gap-6">
      <Switch checked={on} onCheckedChange={setOn} aria-label="Example switch" />
      <Switch checked={false} aria-label="Off" />
      <Switch checked disabled aria-label="Disabled" />
    </div>
  );
}

export function DropdownSpecimen() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="secondary">Sort By</Button>} />
      <DropdownMenuContent align="start" sideOffset={8} className="w-48">
        {/* The label has to sit inside a Group. Base UI's GroupLabel reads a
            context that only Menu.Group and Menu.RadioGroup provide, and throws
            rather than degrading when it is missing — the label exists to name
            a group, so a label with no group has nothing to name. Wrapping the
            items with it is also what gives the group its aria-labelledby. */}
        <DropdownMenuGroup>
          <DropdownMenuLabel>Sort Results</DropdownMenuLabel>
          <DropdownMenuItem>Best Match</DropdownMenuItem>
          <DropdownMenuItem>Most Recent</DropdownMenuItem>
          <DropdownMenuItem>Salary, High to Low</DropdownMenuItem>
        </DropdownMenuGroup>

        <DropdownMenuSeparator />
        <DropdownMenuItem>Reset to Default</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** Tabs (KAN-766), plain and ruled (under a job's header). They move in
 *  place here (`shallow`), as the job page's do. */
export function TabsSpecimen() {
  const tab = useShallowParams().get("tab") === "company" ? "company" : "overview";
  return (
    <div className="flex w-full max-w-md flex-col gap-6">
      <TabLinks
        ruled
        shallow
        label="Job Tabs"
        value={tab}
        options={[
          { value: "overview", label: "Overview", href: "/design-kit/forms" },
          { value: "company", label: "Company", href: "/design-kit/forms?tab=company" },
        ]}
      />
      <TabLinks
        shallow
        label="Resumes & Letters"
        value={tab === "company" ? "cover-letters" : "resumes"}
        options={[
          { value: "resumes", label: "Resumes", href: "/design-kit/forms" },
          { value: "cover-letters", label: "Cover Letters", href: "/design-kit/forms?tab=company" },
        ]}
      />
    </div>
  );
}

/** Both sizes of the segmented control, holding their own choice, so the
 *  thumb's slide can be tried here. The link form looks the same. */
export function SegmentedSpecimen() {
  const [view, setView] = useState("week");
  const [type, setType] = useState("applicant");

  return (
    <div className="flex w-full max-w-sm flex-col gap-3">
      <SegmentedToggle
        label="Calendar View"
        options={[
          { value: "month", label: "Month" },
          { value: "week", label: "Week" },
          { value: "agenda", label: "Agenda" },
        ]}
        value={view}
        onValueChange={setView}
      />
      <SegmentedToggle
        label="Account Type"
        options={[
          { value: "applicant", label: "Applicant" },
          { value: "company", label: "Company" },
        ]}
        value={type}
        onValueChange={setType}
        size="lg"
        className="w-full"
      />
    </div>
  );
}

/** A department picker, as the job composer uses one. */
export function SelectFieldSpecimen() {
  const [value, setValue] = useState("Engineering");

  return (
    <div className="w-72">
      <SelectField
        id="dk-department"
        label="Department"
        value={value}
        onValueChange={setValue}
        options={["Design", "Engineering", "Marketing", "Operations"]}
      />
    </div>
  );
}

/** A pick in its glyph and colour, as Create Event's Type draws one. */
export function GlyphSelectSpecimen() {
  const [value, setValue] = useState("interviewing");

  return (
    <div className="w-72">
      <SelectField
        id="dk-stage"
        label="Stage"
        value={value}
        onValueChange={setValue}
        options={(["applied", "interviewing", "offer", "rejected"] as const).map((stage) => ({
          value: stage,
          label: STAGE_LABEL[stage],
          Icon: STAGE_ICON[stage],
          iconClassName: STAGE_COLOR[stage].onTint,
        }))}
      />
    </div>
  );
}

/** An optional date with Clear in its popover. */
export function DateFieldSpecimen() {
  const [value, setValue] = useState("");

  return (
    <div className="w-72">
      <DateField
        id="dk-date"
        label="Apply By"
        value={value}
        onValueChange={setValue}
        placeholder="Pick a day"
        clearable
      />
    </div>
  );
}

export function MonthFieldSpecimen() {
  const [value, setValue] = useState("");

  return (
    <div className="w-72">
      <MonthField
        id="dk-month"
        label="Start Month"
        value={value}
        onValueChange={setValue}
        clearable
      />
    </div>
  );
}

/** A field that suggests as you type and keeps what is typed, as the
 *  Education form's Degree draws it (the list is lib/degrees.ts). */
export function SuggestFieldSpecimen() {
  const [degree, setDegree] = useState("");
  return (
    <div className="w-72">
      <SuggestField
        id="dk-degree"
        label="Degree"
        placeholder="Bachelor of Science"
        openOnFocus
        browse
        value={degree}
        onValueChange={setDegree}
        suggest={(typed) => suggestDegrees(typed).map((name) => ({ name }))}
      />
    </div>
  );
}

/** Two big answers side by side, as onboarding's "Do you have a resume?"
 *  draws them: each its own tint, a check badge and a bounce on the pick. */
export function ChoiceCardSpecimen() {
  const [plan, setPlan] = useState<"upload" | "build">("build");
  return (
    <div
      role="group"
      aria-label="Do You Have a Resume?"
      className="grid w-full max-w-xl grid-cols-1 gap-3 sm:grid-cols-2"
    >
      <ChoiceCard
        pressed={plan === "upload"}
        onClick={() => setPlan("upload")}
        Icon={(props) => <FileArrowUpIcon weight="duotone" {...props} />}
        tone="bg-brand-tint text-brand"
        title="Yes, I have one"
        line="Upload a PDF or Word file."
      />
      <ChoiceCard
        pressed={plan === "build"}
        onClick={() => setPlan("build")}
        Icon={(props) => <NotePencilIcon weight="duotone" {...props} />}
        tone="bg-positive-tint text-positive-ink"
        title="No, build one for me"
        line="Answer three short questions."
      />
    </div>
  );
}

/** Two tiles of a one-pick question and a radio list, as onboarding and
 *  the uninstall survey draw them. */
export function ChoiceSpecimen() {
  const [tile, setTile] = useState("yes");
  const [radio, setRadio] = useState("slow");

  return (
    <div className="flex w-full max-w-lg flex-col gap-5">
      <div className="grid grid-cols-2 gap-2">
        {["yes", "no"].map((value) => (
          <ChoiceTile
            key={value}
            kind="radio"
            pressed={tile === value}
            onClick={() => setTile(value)}
          >
            {value === "yes" ? "Yes" : "No"}
          </ChoiceTile>
        ))}
      </div>
      <fieldset className="flex flex-col gap-1.5">
        <legend className="sr-only">Why Did You Leave?</legend>
        {[
          ["slow", "It was slow"],
          ["fields", "It filled fields wrong"],
        ].map(([value, label]) => (
          <RadioRow
            key={value}
            name="dk-reason"
            checked={radio === value}
            onChange={() => setRadio(value)}
          >
            {label}
          </RadioRow>
        ))}
      </fieldset>
    </div>
  );
}

/** A real toast in the window's corner: one plain, one with an action, as
 *  Live Activity raises it. Undo here only raises a second toast. */
export function ToastSpecimen() {
  const toast = useToast();

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        onClick={() => toast.show({ message: "Your resume is saved." })}
      >
        Show a Toast
      </Button>
      <Button
        variant="secondary"
        size="sm"
        onClick={() =>
          toast.show({
            message: (
              <>
                <span className="font-medium">Software Engineer Intern</span> from{" "}
                <span className="font-medium">Acme</span> is removed from Auto Apply.
              </>
            ),
            action: {
              label: "Undo",
              onClick: () => {
                toast.show({ message: "Software Engineer Intern is back in the queue." });
              },
            },
          })
        }
      >
        Show One With Undo
      </Button>
      <Button
        variant="secondary"
        size="sm"
        onClick={() =>
          toast.show({
            message: "Saved to your Tracker.",
            actions: [
              { label: "View", onClick: () => {} },
              { label: "Undo", onClick: () => {} },
            ],
          })
        }
      >
        Show One With Two Actions
      </Button>
    </>
  );
}

/** The dropzone. A picked file only shows its preview; nothing uploads. */
export function ResumeUploadSpecimen() {
  const [file, setFile] = useState<File | null>(null);

  return (
    <div className="w-full max-w-md">
      <ResumeUpload file={file} onFileChange={setFile} onRemove={() => setFile(null)} />
    </div>
  );
}

/** The seeker menu's rows as the app draws them: Help is hidden until its
 *  page exists (`HELP_LIVE` in (seeker)/account-status.tsx). */
const ACCOUNT_ROWS: AccountMenuItem[] = [
  { href: "/settings", label: "Settings", icon: <GearIcon aria-hidden className="size-4" /> },
];

/** Signing out from the kit would end a real session, so its row does nothing. */
const noSignOut = () => {};

/**
 * Both bars' account menus: the company bar's bare avatar, then the seeker
 * bar's photo, name and email, passed in as the trigger.
 */
const HOUR = 3600_000;

const alertRow = (
  id: string,
  type: string,
  title: string,
  body: string,
  hours: number,
  unread: boolean,
): NotificationResponse => ({
  id,
  type,
  title,
  body,
  data: [],
  read_at: unread ? null : new Date().toISOString(),
  created_at: new Date(Date.now() - hours * HOUR).toISOString(),
});

const loadRows = async () =>
  notificationItems({
    unread_count: 2,
    notifications: [
      alertRow(
        "1",
        "job_alert",
        "Your 5 Best Matches Today",
        "Software Engineer Intern at Stripe (94% match), and 4 more.",
        2,
        true,
      ),
      alertRow("2", "job_alert", "Your 3 Best Matches Today", "", 26, true),
      alertRow(
        "3",
        "other",
        "An Older Notification",
        "One already read, of another kind.",
        74,
        false,
      ),
    ],
  });
const loadFailed = async () => notificationItems(null);
const noMark = () => {};

/** The bell with rows (two unread, one read), and after a failed read. */
export function NotificationsSpecimen({ className }: { className?: string }) {
  return (
    <>
      <NotificationsBell load={loadRows} markRead={noMark} className={className} />
      <NotificationsBell load={loadFailed} markRead={noMark} className={className} />
    </>
  );
}

export function AccountMenuSpecimen() {
  return (
    <>
      <AccountMenu name="Jordan Reyes" items={[]} onSignOut={noSignOut} />
      <AccountMenu
        name="Alex Chen"
        email="alex.chen@stonybrook.edu"
        items={ACCOUNT_ROWS}
        onSignOut={noSignOut}
      >
        <Avatar name="Alex Chen" className="text-label size-10" />
        <span className="min-w-0">
          <span className="text-label text-ink block max-w-48 truncate font-semibold">
            Alex Chen
          </span>
          <span className="text-note text-ink-meta block max-w-48 truncate">
            alex.chen@stonybrook.edu
          </span>
        </span>
      </AccountMenu>
    </>
  );
}

/** Picked values the student can take back; a cross removes one, and the
 *  last one gone brings them all back so the specimen never stays empty. */
export function RemovableChipSpecimen() {
  const all = ["Boston, MA", "Remote", "New York, NY"];
  const [picked, setPicked] = useState(all);
  return (
    <>
      {picked.map((value) => (
        <RemovableChip
          key={value}
          removeLabel={`Remove ${value}`}
          onRemove={() => {
            const rest = picked.filter((v) => v !== value);
            setPicked(rest.length ? rest : all);
          }}
        >
          {value}
        </RemovableChip>
      ))}
    </>
  );
}
