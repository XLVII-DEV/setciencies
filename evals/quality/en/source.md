# Backups and the 3-2-1 rule

The 3-2-1 rule keeps three copies of the data, on two different types of storage, with one copy off site.

An incremental backup saves only what has changed since the last backup of any kind.

A differential backup saves everything that has changed since the last full backup.

To restore incremental backups you need the full backup and every later increment, in order.

A synchronised folder is not a backup, because a deletion is copied to every device.

A backup that has never been restored in a test cannot be trusted.
