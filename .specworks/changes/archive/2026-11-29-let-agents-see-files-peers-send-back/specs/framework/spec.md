# Spec Delta: framework

## MODIFIED Requirements

### Requirement: REQ-CORE-007 An ask returns the answer

`ask(to, text)` SHALL post a message addressed to peer `to`, wait for that peer's reply, and return it as a `Reply` holding the answer's text, its status, whatever the status, and in `id` the id of the message the answer was posted as, under which `locate` finds what the answer attached. Asking an id that is no peer MUST raise `ValueError`. An `answer` that returns `None` leaves the ask waiting, and what the asked peer later says with `reply_to` set to the question resolves it. A peer MAY ask the user (`LOCAL`). When the asked peer's `answer` fails, the waiting `ask` MUST return the `error` reply the session posts for that failure, and MUST NOT raise the peer's error; its `id` is that error reply's.

#### Scenario: AC-CORE-007.1 The answer comes back

- **WHEN** a peer asks another, whose `answer` returns `Reply("eco: ola")`
- **THEN** `ask` returns a `Reply` with text `eco: ola` and status `answered`

#### Scenario: AC-CORE-007.2 An unknown id

- **WHEN** a peer asks id 99 in a chat with no such peer
- **THEN** `ask` raises `ValueError`

#### Scenario: AC-CORE-007.3 Answered later

- **GIVEN** a peer whose `answer` returns `None`
- **WHEN** it later says a message with `reply_to` set to the question
- **THEN** the waiting `ask` returns that message's text

#### Scenario: AC-CORE-007.4 A peer asks the user

- **WHEN** a peer asks `LOCAL` and the frontend answers
- **THEN** `ask` returns the frontend's answer

#### Scenario: AC-CORE-007.5 The asked peer fails

- **GIVEN** a peer whose `answer` raises `RuntimeError`
- **WHEN** it is asked, and another peer is asked meanwhile
- **THEN** the first `ask` returns a `Reply` with status `error` naming the peer and `RuntimeError`, and the second returns its answer

#### Scenario: AC-CORE-007.6 A question back and a failure

- **WHEN** the answer is `Reply("which city?", status="asked")`, or `Reply("quota exceeded", status="error")`
- **THEN** `ask` returns a `Reply` with that text and that status, and an `error` answer is in the conversation with status `error`

#### Scenario: AC-CORE-007.7 The answer's id

- **GIVEN** a chat with a backend that keeps and links attachments
- **WHEN** a peer asks another, whose `answer` returns `Reply("see [r](r.txt)", (Attachment("r.txt", b"ok"),))`
- **THEN** the returned `Reply`'s `id` is the id of the answer in the conversation, and `locate(reply.id, "r.txt")` links `r.txt`

#### Scenario: AC-CORE-007.8 Answered later, or failed

- **WHEN** the asked peer answers later with a say replying to the question, or its `answer` raises
- **THEN** the returned `Reply`'s `id` is that say's id, or the id of the `error` reply the session posted

### Requirement: REQ-CORE-010 A Reply says what kind of answer it is

`Reply` SHALL carry text, attachments, a `status` and an optional `id`, the message it was posted as: `answered` (the default), `asked` (a question back) or `error`. The status is a string enum, so its value is accepted too; any other status MUST raise `ValueError` when the `Reply` is created. `str()` of a `Reply` MUST be its text alone when it answered, and otherwise its status, a colon, a space and its text; its `repr` stays the dataclass's own. `id` MUST be None unless `ask` returned the `Reply`; one a peer sets on a `Reply` it returns MUST be ignored, the answer being posted under an id of its own.

#### Scenario: AC-CORE-010.1 Answered unless it says otherwise

- **WHEN** `Reply("sunny")` is created
- **THEN** its status is `answered`

#### Scenario: AC-CORE-010.2 The enum and its value

- **WHEN** a `Reply` is created with `status="asked"` or `status=ReplyStatus.ASKED`
- **THEN** both have status `asked`

#### Scenario: AC-CORE-010.3 An unknown status

- **WHEN** `Reply("x", status="maybe")` is created
- **THEN** it raises `ValueError`

#### Scenario: AC-CORE-010.4 Read as text

- **WHEN** `str()` is taken of an answered reply, a question back and a failure
- **THEN** it is `sunny`, `asked: which city?` and `error: quota exceeded`

#### Scenario: AC-CORE-010.5 The repr

- **WHEN** `repr(Reply("sunny"))` is taken
- **THEN** it names the text, the attachments and the status

#### Scenario: AC-CORE-010.6 No id unless ask gave one

- **WHEN** `Reply("sunny")` is created
- **THEN** its `id` is None

#### Scenario: AC-CORE-010.7 A peer's id is ignored

- **WHEN** a peer's `answer` returns a `Reply` whose `id` names another message
- **THEN** the answer is posted under a new id, and the `Reply` `ask` returns carries that new id
