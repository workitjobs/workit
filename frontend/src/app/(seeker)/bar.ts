// The seeker top bar's icon buttons (BAR_ICON) and its title (BAR_TITLE) moved to the shared UI with the bar
// itself (KAN-944, ../../shared-ui/shell.tsx), which WorkIt Auto Apply's window draws too. Its own module still,
// because a layout file may only export what Next.js expects of one.
export { BAR_ICON, BAR_TITLE } from "../../shared-ui/shell.tsx";
