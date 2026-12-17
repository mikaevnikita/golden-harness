# Profile worker: Shape additions

The second pass asks about behaviour of background work:
- when the job runs (event, schedule with time zone, backlog), and what "done" means;
- what happens on a duplicate message, a provider timeout and a crash halfway;
- how late it may be (freshness: "statements reconciled by 09:00 local");
- volume (messages per second, rows per batch) and the time window;
- who is told about failures and breaks, and how (an operations report, an alert).
