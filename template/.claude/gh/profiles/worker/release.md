# Profile worker: Release

Container image. Rolling restart with graceful shutdown. Message schemas stay backward
compatible across one release (consumers first, producers second). Schedules are deployed
paused when the specs say so, then enabled. Rollback: the previous image. The outbox and DLQ
survive.
