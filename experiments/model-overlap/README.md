# How much do our two AIs overlap?

This experiment puts a measurement behind the deck's "ersatz GAN" slide. That slide draws ChatGPT and Claude as two partly overlapping bell curves: the overlap is shared knowledge and shared blind spots, and the parts that don't overlap are where cross-checking pays off. Here we measure the overlap and divergence directly, on text the two models actually wrote for this project.

It uses diversity measures from the EmbDivBench paper (Su, Wegmann, Ploeger & Nguyen, EMNLP 2026), including the two it recommends: **Graph Entropy**, its best single measure, and **MST Dispersion**, its pick for disparity. It also uses **Vendi**, and adds two two-sample tests.

## Data

`build_corpus.py` splits the project's documents into sentences (6–60 words, deduplicated):

| Author | Sources | Sentences |
|---|---|---:|
| ChatGPT | `framework/*.md`, `covariance/*.md` (its release notes), plus its advertising and Criteo design docs | 572 |
| Claude | `independent-checks/README.md`, `adfraud/README.md`, `adfraud/criteo/README.md`, and the showcase slides with speaker notes | 506 |
| Claude, notes only | the three READMEs without the slides (genre check) | 175 |

## Method

Sentences are embedded with **latent semantic analysis**: TF-IDF over word 1–2-grams, reduced to 100 dimensions with truncated SVD and fit on the pooled text. The paper's encoder, MiniLM, couldn't be downloaded in the environment that ran this. `--embedder minilm` uses it where available.

Each of 200 draws samples 200 sentences per author (175 for the notes-only check) and computes:

| Measure | Definition | Reads as |
|---|---|---|
| Vendi (q=1) | exp(−Σ λ log λ), λ = eigenvalues of K/n, K = cosine similarity | effective number of distinct directions |
| Graph Entropy | Σᵢ H(dᵢ· / Σₖ dᵢₖ) (paper eqs. 28–30) | how evenly spread the sentences are |
| MST Dispersion | total edge length of the minimum spanning tree | how far apart the clusters are |
| Added ground | Vendi(A₁ ∪ B) − Vendi(A₁ ∪ A₂), as % of Vendi(A₁ ∪ A₂) | what the other model adds beyond more of the same model |
| Author AUC | 5-fold cross-validated logistic classifier guessing the author; AUC is the chance a random sentence by B scores above a random sentence by A (a ranking measure, not classification accuracy) | 0.5 = can't tell them apart |
| MST mixing | share of MST edges joining the two authors ÷ its value under random labels (Friedman–Rafsky) | 1 = fully mixed, 0 = fully separate |

The **null check** splits one author's sentences into two random halves. A sound instrument should report no added ground, a mixing ratio near 1 and an AUC near 0.5, and it does.

## Results

From `results/summary.txt`; 95% intervals over draws are in brackets.

| Comparison | B adds to A | A adds to B | MST mixing | Author AUC |
|---|---:|---:|---:|---:|
| Null: ChatGPT, split in two | −0% [−3, +3] | +1% [−3, +3] | 0.98 [0.90, 1.05] | 0.52 [0.47, 0.57] |
| Null: Claude, split in two | +0% [−3, +3] | −2% [−5, +1] | 1.06 [0.99, 1.12] | 0.46 [0.41, 0.51] |
| **ChatGPT vs Claude** | **+15% [+11, +20]** | **+16% [+12, +21]** | **0.48 [0.39, 0.56]** | **0.90 [0.86, 0.92]** |
| ChatGPT vs Claude's notes only | +5% [−1, +10] | +22% [+19, +26] | 0.59 [0.51, 0.68] | 0.81 [0.77, 0.85] |
| Robustness: LSA 50 dims | +13% | +17% | 0.48 | 0.90 |
| Robustness: LSA 200 dims | +16% | +13% | 0.48 | 0.89 |
| Robustness: character n-grams | +13% | +13% | 0.43 | 0.92 |

![Overlap results](results/overlap-light.png)

1. **The overlap is partial, not total.** A classifier tells the two authors apart 90% of the time. Their sentences sit next to each other in the spanning tree about half as often as chance would give.
2. **Each adds new ground.** Mixing in the other model raises Vendi diversity by about 15% more than adding the same amount of one's own text. That is the "divergent tails" the ersatz-GAN slide relies on.
3. **The critic mostly patrols the builder's territory.** Drop the slide text and Claude's written notes, which are mostly checks of ChatGPT's work, add only +5% to ChatGPT, and that interval includes zero. ChatGPT adds +22% to Claude. That fits the roles: one model built and ranged widely, the other re-ran and critiqued inside the same ground. It is also the warning from the deck's epistemology slide: errors inside the shared region can slip past both.
4. **Within-author diversity is similar.** Graph Entropy and Vendi are nearly equal for the two authors on the full corpora, so the differences above come from where they write, not how spread out each one is.

## Caveats

- This is text the models wrote in **this project**, in different roles (builder vs. checker, technical notes vs. slides). It is not a measurement of their training knowledge.
- Genre is a confound: the slides are lay explanations. The notes-only row shows how much of the separation it accounts for.
- Role is the bigger confound. A bag-of-words embedding separates builder vocabulary from auditor vocabulary easily, so AUC, MST mixing and added Vendi ground all measure the diversity of the *text each model produced in its role*. None of them shows that the models hold different knowledge or that their errors are independent.
- The clean follow-up is a role swap: Claude builds and ChatGPT reviews, on matched problems, scoring distinct errors found, shared errors and independently verified fixes. Until then the stronger evidence for the two-model workflow is the record of concrete errors caught (see the top-level README).
- `adfraud/README.md` and `adfraud/criteo/README.md` were written by Claude but incorporate material from ChatGPT's drafts, which should make the two look more alike, not less.
- LSA captures shared vocabulary and topic, not meaning. The paper warns that results depend on the embedding model, so a MiniLM rerun is the obvious next check.

## Run it

```bash
python3 experiments/model-overlap/build_corpus.py <ChatGPT's ADVERTISING_MEASUREMENT.md> <ChatGPT's CRITEO_EMPIRICAL_TRANSFER.md> <deck slide .html files>
python3 experiments/model-overlap/analyze_overlap.py --b claude          # main comparison
python3 experiments/model-overlap/analyze_overlap.py --b split           # null check
python3 experiments/model-overlap/analyze_overlap.py --b claude_docs     # genre check
python3 experiments/model-overlap/plot_overlap.py
```

The sentence corpora used for the numbers above are committed in `corpus/`, so the analysis reruns without the original drafts.

## Reference

Su, C., Wegmann, A., Ploeger, E., & Nguyen, D. (2026). Measuring Data Diversity with Embeddings: A Taxonomy and Benchmark for Diversity Measures. *Proceedings of EMNLP 2026*, 11241–11271. [doi:10.18653/2026.emnlp-main.489](https://aclanthology.org/2026.emnlp-main.489/) · code: [nlpsoc/EmbDivBench](https://github.com/nlpsoc/EmbDivBench)
