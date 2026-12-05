# Pipeline Comparison: Incremental vs Refresh

This repository provides **two data pipeline implementations** for processing documentation into Qdrant collections. This guide helps you choose the right pipeline for your needs.

---

## Quick Recommendation

**For most users**: Use the **Refresh Pipeline** (`scripts/refresh_pipeline.py`)
- ✅ Simple, predictable, fast (60-90s)
- ✅ 73% less code to maintain (1,200 vs 4,628 lines)
- ✅ Fixed cost ($0.15 per run)
- ✅ Easy to understand and debug

**For advanced users**: Use the **Incremental Pipeline** (`scripts/run_pipeline.py`)
- ✅ 95%+ cost savings when few changes occur
- ✅ Complete audit trail and change tracking
- ✅ Snapshot-based rollback for disaster recovery
- ⚠️ More complex state management

---

## When to Use Each

### Use Refresh Pipeline (Recommended)

✅ **First-time setup**
- No existing collection to update
- Clean slate approach
- Simpler to understand

✅ **Weekly/monthly updates**
- Predictable schedule
- Fixed cost budget ($0.15/run)
- Don't need granular change tracking

✅ **Simplicity preferred**
- Easy to understand linear workflow
- Minimal state management
- Straightforward debugging

✅ **Consistent performance**
- Fixed 60-90s execution time
- No variable behavior
- Predictable resource usage

✅ **Team environments**
- Easier for multiple contributors
- Less complex mental model
- Simpler code review

**Example Use Cases**:
- Personal documentation search
- Small team internal tools
- Prototyping and experimentation
- Weekly documentation syncs

---

### Use Incremental Pipeline

✅ **Daily updates**
- Frequent sync schedule
- Maximize cost savings
- Only process what changed

✅ **Large-scale deployments**
- Multiple collections to maintain
- High update frequency
- Cost optimization critical

✅ **Change tracking needed**
- Audit trail requirements
- Compliance/governance needs
- Delta analysis and reporting

✅ **Sophisticated operations**
- Snapshot-based rollback
- Disaster recovery planning
- Fine-grained change detection

**Example Use Cases**:
- Production documentation services
- Enterprise deployments
- Multi-tenant SaaS platforms
- Compliance-heavy environments

---

## Feature Comparison

| Feature | Refresh Pipeline | Incremental Pipeline |
|---------|-----------------|---------------------|
| **Lines of Code** | 1,200 | 4,628 |
| **Complexity** | Low (linear) | High (state machines) |
| **First Run Cost** | $0.15 | $0.15 |
| **Subsequent Cost** | $0.15 (fixed) | $0.0004-$0.15 (variable) |
| **Duration** | 60-90s (fixed) | 60-120s (variable) |
| **State Files** | 1 report JSON | 7+ JSON files |
| **Testing** | Easy (unit tests) | Complex (state scenarios) |
| **Debugging** | Simple (linear flow) | Complex (state transitions) |
| **Rollback** | Manual (re-run) | **Automated (snapshots)** |
| **Audit Trail** | Basic (report) | **Comprehensive (JSONL)** |
| **Change Detection** | None (full refresh) | **HTTP headers + content hash** |
| **Deduplication** | None | **AI-driven semantic** |
| **Monitoring** | Basic | **Advanced (cost analytics)** |

---

## Architecture Comparison

### Refresh Pipeline Architecture

```mermaid
graph LR
    A[Start] --> B[download_docs]
    B --> C[process_docs]
    C --> D[sync_docs]
    D --> E[Report]

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#ffe1e1
    style D fill:#e1ffe1
    style E fill:#bbf
```

**Simple linear workflow**:
1. **download_docs** (45s) - Download all documentation sources
2. **process_docs** (12s) - Split all pages from llms-full.txt files
3. **sync_docs** (28s) - Upload all pages to Qdrant
4. **Report** - Generate completion summary

**State**: Single `data/processed/pipeline_report.json` file

**Dependencies**:
- `config.py` - Source configuration
- `models.py` - Pydantic v2 data models
- `skills/` - Three simple skills (download, process, sync)

---

### Incremental Pipeline Architecture

```mermaid
graph LR
    A[Start] --> B[docs-change-detector]
    B --> C{Changes?}
    C -->|No| D[Exit Early]
    C -->|Yes| E[docs-incremental-processor]
    E --> F[docs-qdrant-sync]
    F --> G[Audit Trail]
    G --> H[Snapshot]

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#ffe1ff
    style D fill:#ccc
    style E fill:#ffe1e1
    style F fill:#e1ffe1
    style G fill:#bbf
    style H fill:#bfb
```

**Complex state machine workflow**:
1. **docs-change-detector** - Check HTTP headers (ETag, Last-Modified) + content hash
   - Output: `data/interim/delta/changed_sources.json`
2. **docs-incremental-processor** - Page-level SHA-256 delta detection
   - Output: `data/interim/delta/delta_pages.json`
3. **docs-qdrant-sync** - Batch upsert/delete with snapshots
   - Output: `data/interim/delta/sync_report.json`
4. **Audit Trail** - Append to `data/pipeline_state/audit_trail.jsonl`
5. **Snapshot** - Save to `data/processed/snapshots/` for rollback

**State**: 7+ JSON files tracking changes, deltas, and history

**Dependencies**:
- Same as refresh pipeline PLUS:
- `.claude/skills/docs-*` - Four advanced skills
- `data/pipeline_state/` - Persistent state tracking
- `data/processed/snapshots/` - Qdrant snapshots for rollback

---

## Performance Comparison

### Execution Time

**Refresh Pipeline**:
```
Total: 60-90 seconds (fixed)
├── download_docs: 45s (parallel async)
├── process_docs: 12s (regex parsing)
└── sync_docs: 28s (batch upload)
```

**Incremental Pipeline** (no changes):
```
Total: ~10 seconds (95% faster)
├── docs-change-detector: 8s (HTTP HEAD requests)
├── Short-circuit exit: 2s
└── No processing/sync needed
```

**Incremental Pipeline** (3 sources changed, 20 pages):
```
Total: 60-120 seconds (variable)
├── docs-change-detector: 15s (HTTP + hash)
├── docs-incremental-processor: 30s (delta detection)
└── docs-qdrant-sync: 40s (upsert + snapshot)
```

**Incremental Pipeline** (full refresh, all sources changed):
```
Total: 120-180 seconds (slower than refresh!)
├── docs-change-detector: 20s (all changed)
├── docs-incremental-processor: 60s (all pages)
└── docs-qdrant-sync: 80s (full sync + snapshot)
```

**Verdict**: Refresh pipeline is **faster and simpler** for full refreshes. Incremental pipeline only wins when **few changes** occur.

---

## Cost Comparison

### First Run (Full Refresh)

Both pipelines process all 7,423 pages:

| Pipeline | Embedding Cost | Total Cost |
|----------|---------------|------------|
| Refresh | 7,423 × $0.00002 | **$0.148** |
| Incremental | 7,423 × $0.00002 | **$0.148** |

**Identical cost** for first run.

---

### Subsequent Runs (Typical Update)

**Scenario**: 3 documentation sources changed, 20 pages modified

**Refresh Pipeline**:
```
Cost: 7,423 pages × $0.00002 = $0.148 (same as first run)
Reason: Always processes all pages
```

**Incremental Pipeline**:
```
Cost: 20 pages × $0.00002 = $0.0004
Savings: $0.1476 (99.7% reduction!)
```

**Verdict**: Incremental pipeline provides **massive cost savings** when few changes occur.

---

### Monthly Cost Projection

**Weekly updates** (4 times/month):

| Pipeline | Scenario | Monthly Cost | Annual Cost |
|----------|----------|-------------|-------------|
| Refresh | Always full | $0.59 | **$7.11** |
| Incremental | 10% changed | $0.06 | **$0.71** |
| Incremental | 50% changed | $0.30 | **$3.55** |
| Incremental | 100% changed | $0.59 | **$7.11** |

**Daily updates** (30 times/month):

| Pipeline | Scenario | Monthly Cost | Annual Cost |
|----------|----------|-------------|-------------|
| Refresh | Always full | $4.44 | **$53.28** |
| Incremental | 5% changed | $0.22 | **$2.66** |
| Incremental | 10% changed | $0.44 | **$5.33** |

**Verdict**: Incremental pipeline is **cost-effective** for frequent updates with small change rates.

---

## Code Complexity Comparison

### Lines of Code

| Component | Refresh | Incremental | Difference |
|-----------|---------|-------------|------------|
| Skills | 750 | 2,800 | +273% |
| Models | 150 | 400 | +167% |
| Config | 100 | 150 | +50% |
| Tests | 200 | 1,278 | +539% |
| **Total** | **1,200** | **4,628** | **+286%** |

**Verdict**: Refresh pipeline is **73% smaller** (3.8x less code).

---

### State Management

**Refresh Pipeline**:
```
State Files: 1
└── data/processed/pipeline_report.json
```

**Incremental Pipeline**:
```
State Files: 7+
├── data/interim/delta/changed_sources.json
├── data/interim/delta/delta_pages.json
├── data/interim/delta/sync_report.json
├── data/pipeline_state/last_successful_run.json
├── data/pipeline_state/audit_trail.jsonl (append-only)
├── data/raw/{Source}/.etag
├── data/raw/{Source}/.content-hash.sha256
└── data/processed/snapshots/*.snapshot.json (multiple)
```

**Verdict**: Refresh pipeline has **minimal state**, incremental has **complex state machine**.

---

## Testing Comparison

### Test Suite Size

| Pipeline | Unit Tests | Integration Tests | Total Tests | LOC |
|----------|-----------|-------------------|-------------|-----|
| Refresh | 8 | 2 | 10 | 200 |
| Incremental | 15 | 12 | 27 | 1,278 |

**Verdict**: Incremental pipeline requires **6x more test code**.

---

### Test Complexity

**Refresh Pipeline Tests** (simple):
- Download skill works
- Process skill parses correctly
- Sync skill uploads
- Report generation
- End-to-end pipeline

**Incremental Pipeline Tests** (complex):
- ETag detection
- Last-Modified detection
- Content hash calculation
- Delta detection (add/modify/delete)
- Deduplication logic
- Snapshot creation
- Snapshot rollback
- Audit trail append
- State transitions
- Error recovery
- Idempotency
- Concurrent updates

**Verdict**: Incremental pipeline is **significantly more complex** to test.

---

## Maintenance Comparison

### Debugging Difficulty

**Refresh Pipeline**:
- ✅ Linear flow (easy to trace)
- ✅ Single state file
- ✅ Reproducible runs (no state dependencies)
- ✅ Simple error messages

**Incremental Pipeline**:
- ⚠️ State machine (complex control flow)
- ⚠️ Multiple state files to inspect
- ⚠️ State-dependent behavior
- ⚠️ Complex error scenarios

**Verdict**: Refresh pipeline is **much easier to debug**.

---

### Code Review Complexity

**Refresh Pipeline**:
- ✅ Easy for new contributors
- ✅ Simple mental model
- ✅ Straightforward code paths

**Incremental Pipeline**:
- ⚠️ Requires understanding state machines
- ⚠️ Complex mental model
- ⚠️ Multiple edge cases

**Verdict**: Refresh pipeline is **easier to review and contribute to**.

---

## Migration Path

### From Incremental to Refresh

**Steps**:
1. Stop using `run_pipeline.py`
2. Start using `refresh_pipeline.py`:
   ```bash
   uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
   ```
3. Optional: Clean up incremental state files:
   ```bash
   rm -rf data/interim/delta/
   rm -rf data/pipeline_state/
   rm -rf data/processed/snapshots/
   ```

**Benefits**:
- Simpler codebase (73% less code)
- Easier maintenance
- Predictable costs
- Faster execution (for full refreshes)

**Trade-offs**:
- Lose audit trail
- Lose snapshot rollback
- Higher cost for frequent updates

---

### From Refresh to Incremental

**Steps**:
1. Run incremental pipeline in full mode to establish baseline:
   ```bash
   uv run python scripts/run_pipeline.py --mode full
   ```
2. Future runs will use incremental mode automatically:
   ```bash
   uv run python scripts/run_pipeline.py
   ```

**Benefits**:
- 95%+ cost savings (when few changes)
- Complete audit trail
- Snapshot-based rollback
- Granular change tracking

**Trade-offs**:
- More complex codebase (3.8x more code)
- Harder to debug
- Slower for full refreshes
- More state to manage

---

## Decision Matrix

| Your Situation | Recommended Pipeline | Reasoning |
|----------------|---------------------|-----------|
| **First-time setup** | Refresh | Simpler, faster, easier to understand |
| **Personal/small team** | Refresh | Simplicity > cost optimization |
| **Weekly updates** | Refresh | Predictable cost, simpler maintenance |
| **Daily updates** | Incremental | Cost savings justify complexity |
| **Low change rate (<20%)** | Incremental | Maximize cost savings |
| **High change rate (>50%)** | Refresh | Faster execution for full refreshes |
| **Need audit trail** | Incremental | Built-in change tracking |
| **Need rollback** | Incremental | Snapshot-based recovery |
| **Team with junior devs** | Refresh | Easier to onboard and maintain |
| **Production SaaS** | Incremental | Advanced features justify complexity |

---

## Frequently Asked Questions

### Q: Can I switch between pipelines without losing data?
**A**: Yes! Both pipelines write to the same Qdrant collection. You can switch at any time without data loss.

### Q: Which pipeline is "better"?
**A**: **Refresh pipeline** is better for most users (simpler, faster, easier to maintain). **Incremental pipeline** is better for advanced users with high update frequency and low change rates.

### Q: What if I'm not sure which to use?
**A**: Start with **Refresh pipeline**. You can always switch to Incremental later if cost becomes a concern.

### Q: Can I run both pipelines?
**A**: Technically yes, but **don't**. They have different state management approaches and will conflict. Choose one and stick with it.

### Q: How do I know if incremental is saving me money?
**A**: Check the cost analysis in the pipeline report:
```bash
jq '.cost_analysis' data/pipeline_state/last_successful_run.json
```

### Q: What's the break-even point?
**A**: If **less than 50% of pages change** on each run, incremental pipeline is more cost-effective. Otherwise, use refresh.

---

## Recommendations

### For New Users
1. **Start with Refresh pipeline** (`scripts/refresh_pipeline.py`)
2. Use for first 2-4 weeks to establish baseline
3. Monitor change frequency and costs
4. Switch to Incremental if:
   - Updates are daily or more frequent
   - Less than 20% of pages change per update
   - Audit trail or rollback needed

### For Existing Incremental Users
1. **Consider migrating to Refresh** if:
   - Updates are weekly or less frequent
   - Change rate is consistently >50%
   - Debugging complexity is a burden
   - Team struggles with state management

### For Production Deployments
1. **Use Incremental pipeline** if:
   - Multi-tenant SaaS platform
   - Compliance/audit requirements
   - Need disaster recovery (snapshots)
   - High update frequency (daily+)

2. **Use Refresh pipeline** if:
   - Predictable costs preferred
   - Simpler operations critical
   - Team experience level is mixed

---

## Next Steps

1. **Choose your pipeline** based on this guide
2. **Run the pipeline** for your collection:
   ```bash
   # Refresh pipeline
   uv run python scripts/refresh_pipeline.py

   # Incremental pipeline
   uv run python scripts/run_pipeline.py
   ```
3. **Monitor performance** and costs
4. **Adjust as needed** based on actual usage

**See also**:
- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture overview
- [scripts/REFRESH_PIPELINE_README.md](../scripts/REFRESH_PIPELINE_README.md) - Refresh pipeline detailed guide
- [INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md) - Incremental pipeline validation

---

**Bottom Line**: For 90% of users, the **Refresh Pipeline** is the right choice. It's simpler, faster, easier to maintain, and costs are negligible for typical update frequencies. Reserve the Incremental Pipeline for advanced use cases where cost optimization and audit trail are critical.
