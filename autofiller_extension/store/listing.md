# Chrome Web Store listing (KAN-1087)

What the WorkIt item's Developer Dashboard tabs say, kept here so the next
change to the listing starts from the submitted copy. The summary is not
here: the Store shows `store.json`'s `description` (the package's manifest
description, 132 characters at most). The images are made from real
screenshots of the extension on saved forms (`test/`'s fake job systems),
with a caption band; the icon is `frontend/public/workit-icon.svg` at 96 px
in 16 px of transparent padding.

## Store listing

- **Category:** Workflow & Planning (Productivity)
- **Language:** English (United States)
- **Homepage:** https://workitjobs.ai
- **Support:** https://workitjobs.ai/help-center
- **Privacy policy:** https://workitjobs.ai/privacy
- **Visibility:** Public

### Description

```
WorkIt fills job applications on the hiring systems employers use, with the profile, experience and résumé you keep on WorkIt (workitjobs.ai). You start every fill. WorkIt never submits an application: you review what it filled and click Submit yourself.

HOW IT WORKS
• Sign in to WorkIt at workitjobs.ai. The extension uses that sign-in and has no password of its own.
• Open a job application. The WorkIt panel says whether WorkIt can fill that form.
• Click Autofill This Page. WorkIt fills your name, contact details, links, education, work experience, résumé file and the answers you saved on WorkIt.
• Every field gets a mark: filled, a guess to check, or needs your answer. The ones that need you come first, and Answer 1 of N takes you to each.
• Review the form and submit it yourself.

AUTO APPLY
Queue jobs on WorkIt, then click Start Auto Apply in the toolbar popup. WorkIt opens the applications a few tabs at a time, fills each one and sorts the tabs into Ready and Needs you groups. Nothing is sent until you submit each one.

WHERE IT WORKS
Greenhouse, Lever, Ashby, Workday, iCIMS, SmartRecruiters, Workable, Rippling, Eightfold, Oracle Cloud Recruiting, SAP SuccessFactors, and the TikTok and ByteDance careers sites. On another employer's own careers site, you can allow WorkIt on that one site from the toolbar popup, and remove it again in the settings.

On Workday, where each company asks you to make an account, WorkIt can make it for you with one email and password you set in the settings. That password stays in this browser.

WRITTEN QUESTIONS
Questions that need writing, like "Why do you want to work here?", are yours. Paste your own answer, or connect your own Claude account to WorkIt so your Claude writes them from your experience. The extension itself calls no AI model.

PRIVACY
• Your information comes from your WorkIt account and goes only into the form you start.
• WorkIt does not sell your data or use it for advertising.
• After each fill, the extension sends counts (fields filled, needing you, failed) so we can fix what breaks: never a value, a label or the page's link. You can turn this off in the panel's settings.
• Report a problem sends only what its preview shows you, with your answers taken out.
Privacy policy: https://workitjobs.ai/privacy

Shortcuts: Alt+W opens or closes the panel. Alt+N goes to the next thing that needs you.
```

### Images

| File | Size | Caption |
|---|---|---|
| Store icon | 128×128 | the WorkIt mark |
| Small promo tile | 440×280 | Job applications, filled in one click. You review. You submit. |
| Screenshot 1 | 1280×800 | Open any supported job application. WorkIt is ready. |
| Screenshot 2 | 1280×800 | One click fills it from your WorkIt profile. |
| Screenshot 3 | 1280×800 | Every field checked. What needs you comes first. |
| Screenshot 4 | 1280×800 | You review and submit. WorkIt never submits for you. |
| Screenshot 5 | 1280×800 | Auto Apply your queued jobs from the toolbar. |

## Privacy practices

**Single purpose:** WorkIt fills job application forms on hiring systems with
the user's own WorkIt profile, when the user starts a fill, and tracks the
applications the user sends.

| Permission | Justification |
|---|---|
| `storage` | Keeps the user's settings, the state of Auto Apply's tabs, the employer sites they allowed and the Workday sign-up email and password they set, in Chrome on their computer. |
| `activeTab` | When the user clicks the toolbar button or presses Alt+W, lets WorkIt open its panel in that tab and read the tab's link: to say whether it can fill the page, offer to allow WorkIt on an employer's own careers site, or save the job to WorkIt when the user asks. |
| `scripting` | Puts the WorkIt panel and the form-filling code into a job application tab the user opened: on the supported hiring systems, on employer sites the user allowed, and in a Greenhouse form embedded in an employer's page. |
| `cookies` | Reads the WorkIt website's own sign-in cookie (workitjobs.ai), so the extension calls the WorkIt API as the signed-in user and notices a sign-out. It reads no other site's cookies. |
| `tabGroups` | Auto Apply opens the user's queued applications in tabs and groups them into Ready and Needs you, so the user sees which forms to review. |
| `webRequest` | Observes, never blocks or changes, requests on the supported hiring systems only: to see the hiring system accept the user's own Submit, so the application is marked applied, and to find a Greenhouse form embedded in an employer's page so it can be filled in its frame. Reads no response bodies. |
| `nativeMessaging` (optional) | Off by default. When the user turns on Use My Apply Accounts in the settings, Chrome asks for it, so WorkIt can get one company's login from the user's own WorkIt Auto Apply app on the same computer. |
| Host permissions | `api.workitjobs.ai` and `workitjobs.ai`: WorkIt's own API and website. The hiring systems' hosts (greenhouse.io, lever.co, ashbyhq.com, myworkdayjobs.com and the rest): where the applications WorkIt fills are. Optional `https://*/*`: asked one site at a time, only when the user clicks Allow WorkIt on an employer's own careers site. |

**Remote code:** No. Every script is in the package. The extension fetches
only data from api.workitjobs.ai: the user's profile, and JSON rules that
describe each hiring system's form fields.

**Data collected:** personally identifiable information (the profile it
fills), health information (disability self-identification answers, filled
only where the student saved them), authentication information (WorkIt's
sign-in cookie; the Workday password, kept in Chrome only), web history (the
link of a posting the user fills, to fetch that hiring system's rules and
track the application), user activity (the submit it observes, and the
per-fill counts) and website content (the form's layout, with every value
out, in a problem report the user sends). Certified: not sold or transferred
to third parties outside the approved uses, not used for anything unrelated
to the single purpose, not used for creditworthiness or lending.
