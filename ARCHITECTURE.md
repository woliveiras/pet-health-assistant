# How the clinic answers a scheduling question

Kassandra’s visit meets the notice requirement. Olga already has the requested slot. The scheduling service can explain both facts and tell every client that this particular move is unavailable.

```mermaid
flowchart TD
    Owner[Owner] --> Chat[Conversation agent]
    Chat -->|Clinic procedures| Guidance[Guidance tool]
    Guidance --> Repo[KnowledgeRepository]
    Repo -->|Default| Text[(SQLite FTS5)]
    Repo -->|Optional| Vector[(Embedded ChromaDB)]
    Chat -->|No verified operation| Clarify[Show labeled records and request clarification]
    Chat -->|propose_move| Read[LangGraph proposal]
    Owner -->|Explicit proposal command| Read
    Read --> Check[Clinic.proposal]
    Check --> DB[(SQLite)]
    Check --> Facts[Decision and supporting facts]
    Facts -->|Without display copy| Model[Gemini or Ollama]
    Model --> Candidate[Five factual fields and a layout]
    Candidate --> Validate[Pydantic and fact comparison]
    Facts --> Validate
    Validate -->|Accepted| Selected[Selected layout]
    Validate -->|Rejected or unavailable| Default[Default layout]
    Facts -->|Service message and facts| Render[Render verified facts]
    Selected --> Render
    Default --> Render
    Render --> Answer[Read-only answer]
    Chat -->|Separate reschedule request| Write[Clinic.change]
    Write --> Review{Owner approves proposal?}
    Review -->|No| Stop[Leave calendar unchanged]
    Review -->|Yes| Recheck[Recheck visit and slot in transaction]
    Recheck --> DB
```

## Which scheduling check should I use?

`Clinic.check()` answers one question. Does the original visit meet the minimum notice period? An eligible visit can still have an unavailable target. The historical benchmark calls `Clinic.check_move()` on a fixed calendar. Its two reads could see different states if another client changed the calendar between them.

The agent uses `Clinic.proposal()` to read the visit and target in one SQLite statement. A proposal reserves nothing. The service rechecks the move when the owner approves it. Each clinic connection enables SQLite foreign key enforcement so that a visit must reference an existing pet and slot.

## Guidance lookup

The [repository interface](agent/src/pet_health/knowledge.py) exposes one read operation. Both implementations return at most two notes keyed by document ID. The agent receives the text. The scheduling service owns all eligibility, availability and write checks.

SQLite indexes the three static notes separately from the appointment database. Each tool call opens a private copy of that in-memory index so graph workers never share a connection. The backend treats the first 32 distinct non-stopword tokens in the first 1,024 characters as literal search terms. It ranks lexical matches. Chroma uses embedding similarity and can return a neighbor with no shared terms. The two rankings can differ.

## Four design decisions

1. **The clinic owns the rules.** [The domain](agent/src/pet_health/clinic.py) evaluates notice against the original visit. A single SQLite query reads the visit and target availability for the proposal. The service combines the conditions and lists every blocker. A change to the notice period belongs in the domain.
2. **The explanation needs evidence.** The [proposal graph](agent/src/pet_health/proposal.py) obtains the minimum, remaining time, eligibility, availability and final decision. Both allowed layouts use those values directly. A candidate may select their order. A missing field, a wrong value, extra keys or a failed call selects the default. This narrow task can also use a template alone and skip model inference.
3. **The owner decides what to delegate.** The proposal graph has no write tool. In this demo the owner wants to review a proposed move before execution. The [CLI](agent/src/pet_health/cli.py) shows the concrete visit and slot and accepts an interactive MOVE confirmation. Other users may prefer different arrangements. Retrieved guidance can describe exceptions. It grants no permission to waive a rule.
4. **The service checks again at execution.** A proposal reserves nothing. The write path loads the visit and open slot, requests confirmation, then checks the visit version and notice again under a SQLite write lock. The conditional update verifies the slot identity, timestamp and availability. A stale proposal cannot authorize a different change.

## Scope of the guarantee

The direct command supplies the visit and target. The [chat agent](agent/src/pet_health/graph.py) must select them and call the tool. A completed proposal ends that turn without another free rewrite. In the CLI, a turn without a verified proposal or write result ends with a fixed clarification and any labeled records returned by read tools. Even a direct answer with zero tools cannot supply the terminal’s final prose. This trades conversational flexibility for a narrower output contract. The original experimental graph with `proposals=False` still allows free-form answers. Neither mode guarantees that the model selects the intended visit or time.

The clinic can require reception approval for selected IDs. The proposal and the write path consult that same setting, including the recheck after owner consent. This is an in-memory hold, with no reception approval workflow. The service builds `user_message` from its reason codes and a [catalog](agent/src/pet_health/explanations.py). The model never supplies this field. The standard CLI uses English. The service also accepts `locale="pt-BR"` for this message. A client can display an unfamiliar reason’s message or preserve the refusal when no copy exists.

The benchmark starts after the visit and target have been identified. Guidance retrieval, intent recognition and writes are outside its measured path. A separate [offline test](agent/tests/test_proposal.py) switches the minimum from 48 to 72 hours during confirmation. The transaction rejects the change, a new proposal uses 72, and the renderer rejects the stale candidate. The numbers and appointments are synthetic. This test covers a policy change in the running process, not distributed policy deployment.

## What to measure

Keep three counts. Did the model satisfy the output contract? Did the five factual values agree with the expected case, even if the envelope was invalid? Did the application deliver the expected answer? A correct answer after fallback tells us about the renderer. It cannot establish that the model understood the policy.
