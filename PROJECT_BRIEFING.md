# PodBae × BIT: Project Briefing

**What we built, how it works, what is finished, what is pending, and what we can demo today.**
Status as of November 2026 (Phases 0–3 complete, Phase 4 in progress).

---

## 1. One-minute summary (non-technical)

PodBae helps **independent podcasters grow and earn money**. It finds:
- **partner podcasts** for cross-promotion and guest swaps
- **sponsors** that actually fit the show

and explains *why this one, and why now*.

What we have done:
1. **Rebuilt the PodBae MVP on our own machines** (a working local copy of the website and its API), because the original runs on Replit and we had no access to its code.
2. **Built the "brain" behind it as a separate AI service**, one layer at a time:
   - **Podcast Intelligence:** reads real podcast feeds and understands each show.
   - **Opportunity Engine:** recommends partner shows with a score, a confidence and an explanation.
   - **Sponsor Intelligence:** finds which brands sponsor which podcasts, and recommends sponsors.
   - **LLM refinement (in progress):** an AI language model used *only* where our rules were measured to be weak.
3. Everything runs on **303 real independent podcasts** (35,877 episodes), not invented data.

Our rule throughout: **trust before intelligence**. Every number on screen has a source and evidence. If we don't know something, the product says "not enough data yet" instead of guessing.

---

## 2. Where we started: the MVP

### Did we build the full MVP, or only a skeleton?
**A working replica of the MVP, plus a real AI layer.** The replica is not a drawing: you can sign up, log in, upgrade a tier, swipe, match, chat, create campaigns and use the admin panel. Some third-party services are *simulated*, because we have no accounts or keys for them.

| MVP area | In our replica | Notes |
|---|---|---|
| Landing page, sign-up for 4 roles (podcaster, advertiser, venue, guest) | ✅ Working | same pages and routes as podbae.love |
| Login / sessions / roles / admin | ✅ Working | password hashing, session cookies |
| Tiers Flirt / Date / Commit + upgrade | ✅ Working | limits enforced (e.g. Flirt 3 partner cards per day) |
| Payments (Lemon Squeezy in the live MVP) | 🟡 **Simulated** | a mock checkout page; a "payment provider" seam is ready for Stripe or Lemon Squeezy |
| Messaging (CometChat in the live MVP) | 🟡 **Local replacement** | chat stored in our own database |
| Swipe → mutual match → message | ✅ Working | |
| Discover / profiles / partners / schedule | ✅ Working | |
| Advertiser wizard + campaign builder | ✅ Working | + a new optional "Company website" field (Phase 4) |
| Venue and guest submission forms | ✅ Forms only | venue intelligence not built yet |
| "Hey Bae" chat | 🟡 **Mock replies** | the real agent (Bae) is a later phase |
| Old matching (tag overlap) | ✅ Kept as a fallback | replaced by our Opportunity Engine (`ENGINE=legacy` switches back) |

How we rebuilt it: there is no public repository, so we mapped the live site's public frontend and public endpoints. We then rebuilt the same stack: React, Express, Drizzle, Postgres. That way our AI service can later plug into PodBae's real backend with minimal change.

---

## 3. What PodBae asked for (official requirements) vs. what is done

| Requirement (PodBae × BIT document) | Status | Where |
|---|---|---|
| Research, codebase evaluation, architecture recommendation | ✅ Done | `PodBae_AI_Project_Plan.md` |
| **Podcast Intelligence** layer | ✅ Done | Layer 1 (Phase 1) |
| **Sponsor Intelligence** layer | ✅ Done | Layer 2 (Phase 3) |
| **Venue & Partnership Intelligence** layer | ⬜ Not started | Layer 3 |
| Deterministic **Opportunity Engine** using Vibe Logic™ | ✅ Done for podcast partners and sponsors (draft weights, awaiting founder approval) | Layer 4 (Phases 2–3) |
| Explain **why** it fits and **why now** | ✅ Done | template explanations + faithfulness checker |
| **Verified** data over hallucination | ✅ Core design | data tiers, provenance, evidence, "Verified" only when proven |
| Verified professional contacts | 🟡 Partial | official website / contact routes only; never personal e-mails |
| Proactive recommendations (partners, sponsors) | ✅ Done | dashboard cards |
| Recommendations for guests, venues, growth | ⬜ Pending | guests are a weaker need (7% of creators) |
| **Bae** agent that explains and helps act | ⬜ Pending | Layer 5 (LLM foundation being built in Phase 4) |
| Action workflows: save, contact, track outcomes | 🟡 Partial | save / dismiss with reason / mark contacted / message / invite are logged; outcome tracking and drafting are Layer 5–6 |
| Website / customer-journey improvements | 🟡 Partial | replica + new opportunity cards; payment is still a mock |
| Platform engineering: Git/GitHub, auth, API security, secrets, testing | ✅ Done locally | GitHub repo, service-token auth, `.env` secrets, 290+ automated tests |
| OpenAI APIs / embeddings, NLP, semantic search, ranking | ✅ Equivalent built | local embeddings + semantic search + deterministic ranking; LLM in Phase 4 |
| Rephonic API, Taddy API | 🟡 Connectors built, **not active** | no paid keys; they never return fake data |

---

## 4. What we built, layer by layer

### Phase 1: Layer 1, Podcast Intelligence + "Trust Spine" ✅
**Non-technical:** the system reads a podcast's public feed and builds a profile of the show: topics, style (interview, solo, co-hosted…), feel or vibe, guest-friendliness, tone, and brand-safety. Each item shows how sure we are and the evidence for it.

**Technical:**
- **Ingestion:**
  - RSS feeds fetched with `httpx`, using conditional GET (ETag / Last-Modified) so unchanged feeds are not re-downloaded.
  - Retries, encoding repair, size limits, and SSRF protection on every redirect.
  - Failures are classified (`dns`, `timeout`, `http_4xx`, `invalid_xml`…).
- **Understanding, with no LLM:**
  - topics from a fixed taxonomy: each topic needs evidence from 2 texts
  - guest-detection rules
  - style rules (`unknown` when not confident)
  - tone, values and brand-safety word lists
  - vibe from embeddings calibrated across the whole corpus
- **Similarity:** content embeddings plus a numeric "style vector". This fixed an early problem where unrelated shows scored 0.97 similar.
- **Trust Spine, shared by every layer:**
  - **Provenance:** every field stores its source, tier (*Verified > Creator-provided > Estimated > AI-inferred*), method, confidence and freshness.
  - **Evidence:** snippets for each value.
  - **Cost ledger and budgets, background jobs, audit log, and a guard against untrusted content.**
- **Identity:** duplicate shows are merged only on a strong signal: podcast GUID, iTunes ID, the same owner (stored only as a salted hash), the same artwork, or shared episode GUIDs.
- **Creator analytics upload:** a creator can upload a CSV of their own stats, with column mapping. That data is stored as *creator-provided*.

### Phase 2: Layer 4, Opportunity Engine for podcast partners ✅
**Non-technical:** for each podcaster, the engine finds partner shows for cross-promos, guest swaps and feed swaps. Every card shows four separate things:
- **Fit (0–100):** how well it matches
- **Evidence confidence (High / Medium / Low):** how reliable the data is
- **Commercial status (Discovery lead / Potential lead / Verified):** how actionable it is
- **Conversion:** "Not enough data yet", until real outcomes exist

It **never pads** the list: if only one good match exists, it shows one.

**Technical:**
- **Pipeline:** candidates (embedding neighbours + shared topics) → **hard gates**, each with a reason code → **Fit**.
  - Gates: self, same owner, opted out, inactive, language, blocked categories, cooldowns, and others.
  - Fit is a weighted average of the *available* factors: topic alignment, content similarity, vibe, format, activity, openness to collaboration.
- **Missing data is never guessed.** The factor is left out, the other weights are re-normalised, and confidence drops.
- **Confidence formula:** coverage^0.5 × input quality (tier-weighted).
- **Why-now triggers:** e.g. "recently published a guest episode", "posting more often".
- **Explanations:** written from fixed templates. A **faithfulness checker** guarantees every number in the text comes from the data.
- **Deterministic:** the same input gives the same output. It is versioned (`fit-draft-v2`), and the weights are a **draft awaiting the founder's approval**.
- **Resilient:** if the AI service is down, the app shows the last cached list with a "may be outdated" banner.

### Phase 3: Layer 2, Sponsor Intelligence + sponsor opportunities ✅
**Non-technical:** we scan every episode description and transcript for ads ("this episode is sponsored by…", promo codes, "go to brand.com/show"). That tells us **which brands sponsor which kinds of shows**. Then we recommend brands that sponsor shows *similar to yours*. This is the "lookalike sponsorship" idea.

**Technical:**
- **8 evidence classes:**
  - declared sponsorship
  - likely sponsorship
  - affiliate
  - podcast promo
  - self-promotion
  - network disclosure (ad-tech boilerplate)
  - organic mention
  - uncertain

  Only *declared* and *likely* sponsorships count as sponsorship history.
- **Brand names:** extracted with **GLiNER**, a local zero-shot named-entity model, plus a rules fallback.
- **Brands are identified by website domain first**, using `tldextract` offline. Different spellings are never auto-merged.
- **28 brand categories:** sensitive ones (alcohol, gambling, cannabis, dating…) need an explicit keyword, and are gated by default for kids/family shows.
- **Sponsor opportunities** run on the **same engine** as partners. The factors are lookalike affinity, momentum, category fit, recency and breadth.
- **"Verified"** only when the brand is a **registered PodBae advertiser**, matched by its website domain, never by name.
- **Admin review tools:**
  - `/admin/sponsors/review`: humans judge detections.
  - `/admin/sponsors/brands`: merge, split, categories, registrations.
- **Privacy:** contact lines are removed before storage. Result: **0 of 59,875 stored snippets contain an e-mail.**

### Phase 4: LLM refinement 🟡 (code complete, full run pending)
**Non-technical:** an AI language model now helps, but **only where our rules were measured to be weak**. For example, our rules could not decide the conversational style of 44% of shows. The AI never replaces our rules: it gives a **second opinion with a quote from the source text**, and a human decides when they disagree.

**What the LLM does:**

| Task | When it runs | Safety rule |
|---|---|---|
| Conversational style | the rules say "unknown" or are unsure | must quote the episode text; otherwise stays "unknown" |
| Guest detection | the rules are ambiguous | quote per guest episode; guest names are never stored as data |
| Extra topics | the rules found fewer than 3 topics | only from our fixed topic list; 2 quotes from 2 different episodes |
| "Uncertain" ad detections (406) | always | the AI can never create a "declared" sponsorship on its own (capped at "likely") |
| Audit of "organic mentions" | a sample | estimates how many ads the rules missed; promoted items go to human review |
| Brand categories | active brands | quote required; sensitive categories need an explicit word |
| Clean brand names ("Uncommongoods" → "Uncommon Goods") | name taken from a domain | applied only if the exact name appears in ≥ 2 ads; otherwise an admin approves it |
| Rewording card explanations | only cards actually shown | must pass the faithfulness check (no new numbers or names); otherwise the template text stays |

**Safety design:**
- **One privacy filter:** only *public podcast content* (show and episode text, ad snippets, brand names) can leave the machine. User e-mails, creator settings, labels and app data are refused, and a test proves it.
- **Prompt-injection guard:** feed text is treated as data, never instructions. Answers must match a strict schema; extra fields are rejected.
- **Every quote is checked** to appear word-for-word in the source.
- **Same input → cached, identical answer.** Bounded retries. A rate limit *pauses* the job instead of failing it.
- **AI confidence is capped at 0.6**, and AI values never override verified or creator-provided data.
- **Kill switches:** `LLM_PROVIDER=mock` or `INTEL_LLM_REFINE=false` returns the system to exactly the Phase 3 behaviour.
- **Admin tools:** "Rules vs AI disagree" filters on the label, review and brand pages, so humans check the disagreements first. The AI is never treated as a labeller.

---

## 5. The data: what we have and where it comes from

| Data | Source | Real or demo? | Size |
|---|---|---|---|
| **Podcasts (shows)** | **iTunes Search API** (free, no key) to *find* independent, active shows and their feed URL; then each show's **public RSS feed** | **Real** | 303 shows across 12 category groups |
| **Episodes** | RSS feeds: title, description / show notes, date, duration, categories, `podcast:person` tags | **Real** | 35,877 episodes |
| **Transcripts** | RSS `podcast:transcript` tags (only shows that publish them) | **Real** | 422 transcripts |
| **Brands / sponsors** | **Derived by us** from the ads inside podcasters' show notes and transcripts. Not bought from a brand database | **Real, derived** | 988 brands (260 active, 57 on 2+ shows) |
| **Sponsorship events** | Our scan of every episode and transcript | **Real, derived** | 59,875 classified detections |
| Brand helper lists | Hand-written YAML: aliases, platform denylist, 28 categories, overrides | Curated by us | small files |
| **Users, demo podcasters, advertisers, venues** in the app | Seed script | **Fake demo accounts** (`demo=true`) | ~30 accounts |
| Demo "members" | 21 demo accounts linked to *real* shows in the store, so the engine has members to match | Demo accounts on real shows | 21 |
| Audience size / geography | Not available (needs Rephonic or creator uploads) | none | those engine factors are disabled |

"Independent and active" means: not on a network blocklist, a new episode within 90 days, and at least 5 episodes (`services/ai/seed/independent.yaml`).

**Where the data lives:**
- `data/intel.db`: the intelligence store (SQLite)
- `data/pglite`: the app database

Both are kept out of GitHub (~310 MB, and private).

---

## 6. Technology: what we use and why

| Part | Technology | Why |
|---|---|---|
| Website | React, TypeScript, Vite, TanStack Query, wouter, Radix/shadcn, Tailwind | **Same stack as the live PodBae MVP**, so our work transfers directly |
| App backend | Node.js + Express, Drizzle ORM, zod contracts | Same as the live MVP; contracts shared between web and API |
| App database (local) | **PGlite**: embedded Postgres | Real Postgres SQL with no installation; production uses normal Postgres |
| AI service | **Python + FastAPI** (separate service) | The ML ecosystem is in Python; a separate, versioned HTTP API means it can plug into PodBae's real backend later. Protected by a service token and listening only on localhost |
| Intelligence store | SQLAlchemy + Alembic, **SQLite + sqlite-vec** (local); Postgres + pgvector planned for production | Fast local vector search; migrations keep the schema versioned |
| **RSS reading** | `httpx` (download, conditional GET, retries) + **`feedparser`** (parsing) + **`lxml`** (podcast-namespace tags) | `feedparser` is the standard, robust RSS/Atom parser; `lxml` reads Podcasting 2.0 tags (`podcast:transcript`, `podcast:person`, `podcast:guid`) |
| Show discovery | **iTunes Search API** | Free, no key, large catalogue. Podcast Index and Taddy connectors are built but need keys |
| Language detection | `langdetect` | Local; the declared language wins unless detection is confident on enough text |
| Embeddings / semantic search | **`multilingual-e5-small`** (sentence-transformers, local GPU) | Free, multilingual, small enough for a laptop GPU, good quality for similarity |
| Brand-name extraction | **GLiNER** (`gliner_small-v2.1`) | Zero-shot entity extraction with no training data; Apache-2.0 licence (commercial use OK); runs locally |
| Domain handling | `tldextract` (offline) | Correct "registrable domain" (e.g. `shop.brand.co.uk` → `brand.co.uk`) without network calls |
| LLM (Phase 4) | **Ollama** | One interface for local and cloud models (see section 7) |
| Testing | pytest, vitest, Playwright, ESLint, TypeScript checks, a custom `doctor` script | Automated proof that each layer works |

---

## 7. The LLM plan: demo vs. production

| | Demo / development (now) | Production (planned) |
|---|---|---|
| Model | **Local / Ollama models**: `llama3.1:8b` on a laptop, `gpt-oss:120b` on the college machine | A **large hosted model**, e.g. **Claude** or OpenAI |
| Why | Free, no data leaves the machine, good for building and testing the safety rules | Better accuracy on nuanced text (style, ad vs. organic mention, categories) |
| Cost | 0 | Per-token; every call is already logged in the cost ledger with tokens and latency, so cost per show is measurable |

**What changes for production:**
- Only the **provider adapter**. The privacy filter, strict schemas, quote checks, cache, budgets, kill switches and human review stay the same.
- An OpenAI and an Anthropic (Claude) provider already exist in the Phase 1 code. The Phase 4 client needs one small adapter class to use them. **That adapter is not written yet**; it is a small, well-defined task.

**Lesson from the demo run:** on a laptop with a 6 GB GPU, the 8-billion-parameter model ran partly on the CPU, at about 30 seconds per call, and overheated the machine. We stopped it at ~230 of 303 shows and will finish on the college machine with `gpt-oss:120b`. This also supports using a hosted model in production.

---

## 8. Testing: what has been done

| Test type | Result |
|---|---|
| **AI service tests (pytest)** | **257 passing**. They cover ingestion and failures, the trust spine, Layer 1 understanding, the opportunity engine, sponsor detection, and the Phase 4 LLM safety rules (privacy, injection, kill switches, outages, caching, faithfulness) |
| **API tests (vitest)** | **35 passing**: tiers, opportunities, sponsor cards, AI-down fallback, advertiser website → Verified |
| **Browser test (Playwright smoke)** | **32 of 32 pages clean** (last full run in Phase 3): logs in as every role, screenshots every page, checks for errors |
| Code quality | TypeScript typecheck, ESLint and production build: clean |
| Environment check (`npm run doctor`) | PASS on a clean restart |
| Measurement scripts | Layer 1, Layer 4 and Layer 2 evaluations, with numbers in the `EVAL_*.md` reports |
| **Human evaluation** | ⚠️ **0 labels so far.** The labelling and review tools are built, but nobody has labelled yet, so **accuracy is not yet measured** |

**Key measured results:**

| | Result |
|---|---|
| Partner matches | ≥ 1 for **275 / 303** shows; honest "no good match" for 28 (9.2%) |
| Sponsor recommendations | ≥ 1 for **282 / 303** shows; 0 explanation faithfulness problems |
| Shows with sponsorship history | 111 (36.6%). Another 30 run ads we cannot see in text (dynamic audio ads), so this is a lower bound |
| Brand-merge test | 0 wrong merges |
| Privacy | 0 e-mails in 59,875 stored ad snippets |

---

## 9. Pending work

| Item | Phase | Notes |
|---|---|---|
| Finish the LLM run (Layer 1 leftovers, uncertain ads, organic audit, categories, names) | 4 | to run on the college machine with `gpt-oss:120b` |
| LLM evaluation + `PHASE4_REPORT.md` and `EVAL_LLM.md` | 4 | coverage gained (e.g. "unknown style 44% → x%"), rules-vs-AI agreement |
| Production LLM adapter (Claude / OpenAI) | 4–5 | small adapter class; the same safety pipeline |
| **Human labelling** (30 shows, partner pairs, sponsor detections) | all | needed to measure accuracy; needs 2+ people |
| **Founder approval** of Vibe Logic weights and policies | 2–3 | factor weights, sensitive-category policy, exclusivity, tier limits |
| Layer 3: Venue & Partnership Intelligence | — | not started |
| Layer 5: **Bae agent** (explain + act with permissioned tools; draft outreach) | — | not started; can build on the provenance store, engine, phraser and LLM provider |
| Layer 6: outcome tracking and learning (replies, deals, revenue) | — | event logging exists; learning not started |
| Real payments (Stripe / Lemon Squeezy), real messaging | platform | mock or local now; seams ready |
| Audience data (Rephonic or creator uploads at scale) | 1–2 | would switch on the audience-size and geography factors |
| Production database (Postgres + pgvector), deployment | platform | designed, not tested |
| Integration into PodBae's real backend | platform | needs repo access; only the Express → AI calls change |

---

## 10. What is ready to demo today

**Before the demo:**
1. Run with the LLM **off**, so it is stable and the laptop stays cool: `LLM_PROVIDER=mock` in `.env`.
2. `npm run doctor`, then `npm run dev`.
3. Open http://localhost:5173.
4. Make sure the demo members exist: Admin → Engine → **"Set up demo members"** (takes a minute).

| # | Show this | Login | Point to make |
|---|---|---|---|
| 1 | Landing page, sign-up flow, tiers | — | Faithful replica of podbae.love |
| 2 | **Intelligence page** for a real show | `podcaster@podbae.local` / `demo123` | Topics, style, vibe, each with a *tier*, a *confidence* and *evidence* |
| 3 | **Partner cards** on the dashboard | `mindful@demo.podbae.local` / `demo123` (Commit) | Fit, confidence, commercial status, "why now", **Show breakdown** (used / missing / disabled factors) |
| 4 | **Sponsor cards** | same account | "Brands that sponsor shows like yours", with the ad evidence |
| 5 | Tier gating | `podcaster@podbae.local` (Flirt) | Sponsor cards locked, 3 partner cards per day, never padded |
| 6 | Honest "no match" | `nomatch@demo.podbae.local` / `demo123` | It says so instead of inventing matches |
| 7 | **Admin → Engine tab** | `admin@podbae.local` / `admin123` | Coverage, gates, readiness mix, sponsor metrics, LLM panel |
| 8 | **Sponsor review** + **Brands** pages | admin | Human review of detections; brand merge, split and categories |
| 9 | Human labelling tools | admin → `/admin/labels`, `/admin/labels/pairs` | How accuracy will be measured |
| 10 | Advertiser "Company website" field | `brand@podbae.local` / `demo123` → campaign builder | How a brand becomes **Verified** (domain match, never name) |
| 11 | AI-down resilience (optional) | stop the AI service | Cards still show, with a "may be outdated" banner |

**Show as "built, being finalised":** the Phase 4 AI features ("Rules vs AI disagree" filters, AI-reworded card text). They need the full LLM run first.

---

## 11. Decisions we need from PodBae

| # | Decision | Why it blocks us | Our default until decided |
|---|---|---|---|
| 1 | **Approve Vibe Logic™**: factors, weights and the Fit threshold (55 partners / 45 sponsors) | The founder owns the methodology; today's weights are drafts | `fit-draft-v2` / `sponsor-draft-v1` |
| 2 | **Launch priority**: partners, sponsors, venues, or the Bae agent first? | Decides the next 2–3 months of work | Bae agent on top of partners + sponsors |
| 3 | **Sponsor policy**: sensitive categories (alcohol, gambling, cannabis, dating…) off for everyone or only kids/family shows? Should a sponsor block its competitors automatically? | Changes which brands creators see | Kids/family only; exclusivity only when the creator declares it |
| 4 | **Production LLM and budget**: Claude or OpenAI? Monthly cap? OK to send *public* podcast text to that provider? | Cost, accuracy and data policy | Local model only; nothing sent to a cloud LLM |
| 5 | **What "Verified" means**: require a company website at advertiser sign-up? What counts as a verified contact? | Only domain-matched advertisers can be Verified | Optional website; never personal e-mails |

## 12. Our 5 main open questions

1. **Real codebase:** when can we access the Replit code (or a GitHub copy) and a staging environment? Our replica was rebuilt from the public site, so the integration plan depends on this.
2. **Real users:** are there real (waitlist) podcasters and advertisers we may test with, with consent? Today all app users are demo accounts.
3. **Paid data:** will PodBae license **Rephonic** (audience size, geography, sponsors) or Podchaser? Without audience data, two engine factors stay switched off.
4. **Success metric:** what proves success by March/April 2027? For example, the number of partnerships started, the outreach reply rate, or paid upgrades. This decides what Layer 6 measures.
5. **Venues:** is the venue layer needed for the May 2027 launch, and for which cities (NYC, ATL, LA)? It needs a Places API and its own budget.

## 13. What we need from PodBae

| Area | What we need |
|---|---|
| **Access** | Replit repo or GitHub access, a staging environment, DB schema and API notes; sandbox keys for Lemon Squeezy and CometChat |
| **Data** | Real or waitlist podcaster and advertiser lists (with consent); past partnerships or deals and their results; **10–20 founder examples of good and bad matches**; the Vibe Logic description document |
| **API keys / budget** | Podcast Index (free key), Taddy, Rephonic (if licensed), the production LLM key with a monthly cap, a Places API key (venues); GPU or cloud credits for heavy jobs |
| **People / time** | 30 min each week with the founder to review recommendations; **2+ people for ~2 hours** to label 30 shows and partner pairs (needed to measure accuracy); the CTO for integration; the faculty SPOC for reviews |
| **Policy / legal** | Privacy policy and terms wording; rules for contacting brands; data-retention rules |

---

*Detailed reports: `podbae-local/PHASE1_REPORT.md`, `PHASE2_REPORT.md`, `PHASE3_REPORT.md`, `EVAL_LAYER1.md`, `EVAL_LAYER4.md`, `EVAL_LAYER2.md`, and the full plan in `PodBae_AI_Project_Plan.md`.*
