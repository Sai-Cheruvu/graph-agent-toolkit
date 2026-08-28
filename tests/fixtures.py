"""Invented mailbox and calendar fixtures. No real tenant data."""

MESSAGES = [
    {
        "id": "m1",
        "subject": "Interview invitation — Azure AI Engineer",
        "isRead": False,
        "from": {"emailAddress": {"address": "talent@example-corp.test", "name": "Talent"}},
        "bodyPreview": "We would like to book a time to speak with you.",
        "receivedDateTime": "2026-08-24T09:12:00Z",
    },
    {
        "id": "m2",
        "subject": "Your application has been received",
        "isRead": True,
        "from": {"emailAddress": {"address": "noreply@example-jobs.test", "name": "Jobs"}},
        "bodyPreview": "Thanks for applying. Call 0412 345 678 with questions.",
        "receivedDateTime": "2026-08-22T22:03:00Z",
    },
    {
        "id": "m3",
        "subject": "Weekly platform report",
        "isRead": False,
        "from": {"emailAddress": {"address": "reports@example-corp.test", "name": "Reports"}},
        "bodyPreview": "Retrieval accuracy held steady this week.",
        "receivedDateTime": "2026-08-25T01:00:00Z",
    },
]

EVENTS = [
    {"id": "e1", "subject": "Standup", "start": {"dateTime": "2026-08-27T09:00:00"}},
    {"id": "e2", "subject": "Design review", "start": {"dateTime": "2026-08-27T14:00:00"}},
]

FILES = [
    {"id": "f1", "name": "retrieval-eval-notes.md"},
    {"id": "f2", "name": "agent-architecture.pptx"},
]

FIXTURES = {"messages": MESSAGES, "events": EVENTS, "files": FILES}
