from datetime import datetime


class EventQueue:
    """Compatibility adapter for existing research-node event producers."""
    def __init__(self, journal, job_id):
        self.journal, self.job_id = journal, job_id

    def append(self, item):
        self.journal.append(self.job_id, item)


class JobState(dict):
    def __init__(self, journal, job_id):
        self.journal, self.job_id = journal, job_id
        super().__init__(journal.create(job_id))
        self['events'] = EventQueue(journal, job_id)

    def update(self, *args, **kwargs):
        changes = dict(*args, **kwargs)
        changes.setdefault('last_update', datetime.now().isoformat())
        state = self.journal.transition(self.job_id, changes)
        super().update(state)


class JobRegistry(dict):
    def __init__(self, journal):
        super().__init__()
        self.journal = journal

    def __missing__(self, key):
        item = JobState(self.journal, key)
        self[key] = item
        return item

    def __contains__(self, key):
        return super().__contains__(key) or self.journal.snapshot(key) is not None

    def __getitem__(self, key):
        if super().__contains__(key):
            item = super().__getitem__(key)
            snapshot = self.journal.snapshot(key)
            if snapshot is not None:
                dict.update(item, snapshot)
            return item
        return self.__missing__(key)
