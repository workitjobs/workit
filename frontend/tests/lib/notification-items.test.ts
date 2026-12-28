import assert from "node:assert/strict";
import { test } from "node:test";

import {
  notificationItems,
  type NotificationResponse,
} from "../../src/shared-ui/notification-items.ts";

const row = (over: Partial<NotificationResponse>): NotificationResponse => ({
  id: "a",
  type: "job_alert",
  title: "Your 4 Best Matches Today",
  body: "",
  data: [],
  read_at: null,
  created_at: "2026-12-22T12:00:00Z",
  ...over,
});
const titleOf = (over: Partial<NotificationResponse>) =>
  notificationItems({ notifications: [row(over)], unread_count: 1 }).items[0].title;

test("a job alert's title loses its day, which goes stale in the bell", () => {
  assert.equal(titleOf({}), "Your 4 Best Matches");
  assert.equal(titleOf({ title: "Your 1 Best Match Today" }), "Your 1 Best Match");
});

test("another kind keeps its title whole", () => {
  assert.equal(titleOf({ type: "reply", title: "Interview Today" }), "Interview Today");
});

test("no list is a failed read, never an empty bell", () => {
  assert.equal(notificationItems(null).failed, true);
  assert.equal(notificationItems({ error: "offline" } as never).failed, true);
});

test("an empty list is not a failure", () => {
  assert.deepEqual(notificationItems({ notifications: [], unread_count: 0 }), {
    items: [],
    unreadCount: 0,
    failed: false,
  });
});
