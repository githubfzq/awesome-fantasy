---
name: apple-calendar
description: Read, create, update, and delete Apple Calendar events on the local macOS machine. Use this skill when the user wants to inspect calendars, list events in a bounded time window, or modify Apple Calendar items directly from OpenClaw on a Mac.
---

# Apple Calendar

Use this skill for local Apple Calendar work on macOS. It is backed by a native Swift CLI that talks to `EventKit`, so responses are structured JSON and changes apply directly to Calendar data on this Mac.

## First Run

Run `./scripts/apple-calendar authorize` before the first read or write. macOS will prompt for Calendar access. If OpenClaw runs under a different host app, grant Calendar access to that host as well.

## Workflow

1. Use absolute timestamps, preferably ISO 8601 with a timezone offset.
2. Run `./scripts/apple-calendar list-calendars` to discover the target calendar.
3. For reads, use `list-events` with a bounded `--start` and `--end`.
4. For updates or deletes, reuse the returned event `id`.
5. For destructive actions, only run them when the user clearly asked for the change.

## Commands

```bash
./scripts/apple-calendar authorize
./scripts/apple-calendar list-calendars
./scripts/apple-calendar list-events --start 2026-03-22T00:00:00-04:00 --end 2026-03-23T00:00:00-04:00 --calendar Work
./scripts/apple-calendar get-event --id EVENT_ID
./scripts/apple-calendar create-event --calendar Work --title "Planning" --start 2026-03-22T15:00:00-04:00 --end 2026-03-22T15:30:00-04:00 --location "Zoom"
./scripts/apple-calendar update-event --id EVENT_ID --title "Updated title" --notes "Revised agenda" --span this
./scripts/apple-calendar add-attendees --id EVENT_ID --emails "person1@example.com,person2@example.com"
./scripts/apple-calendar delete-event --id EVENT_ID --span this
```

## Notes

- `--calendar` accepts either a calendar title or a calendar identifier. Exact matches are preferred.
- `list-events` supports `--query` and `--limit` for filtering.
- `update-event` treats `--location ""`, `--notes ""`, and `--url ""` as clear operations.
- `add-attendees` appends invitees by email to an existing event and returns the refreshed attendee list.
- `add-attendees` uses Calendar.app automation in addition to `EventKit`, so macOS may prompt the host app for Automation permission to control Calendar.
- Attendee edits depend on an invite-capable calendar account. Local calendars may not support sending invitations.
- `--span future` applies recurring-event updates or deletes to future items in the series. The default is `this`.
- All commands print JSON to stdout and return a non-zero exit code on failure.
- 查中国法定节假日可用本机已订阅的只读日历 **「中国假日」**（Exchange 源，`list-calendars` 可见）：`./scripts/apple-calendar list-events --start 2026-01-01T00:00:00+08:00 --end 2026-12-31T23:59:59+08:00 --calendar "中国假日"`。注意它**只记节日当天**（元旦1/1、春节初一至初三、清明1天、劳动节5/1、端午、中秋、国庆1-7），**不含调休上班日，也不是完整放假区间**——要算工作日/调休必须再配国务院办公厅当年通知（`web_search "国务院办公厅关于<年>年部分节假日安排的通知"`）。另有一个「中国农历」日历同名不同源，不含节假日信息。
