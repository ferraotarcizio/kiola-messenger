# Retrieval benchmark: abl-prefix

- Run: 2026-11-30 12:38:14, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `dev`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 144 hits, 411 computed.

## Corpus

| pipeline | group | documents | chunks |
|---|---|---|---|
| proposed | en | manual_en, report_en, study_en | 28 |
| proposed | es | hypertension_es, hypertension_en | 142 |
| proposed | legal | gdpr_en, gdpr_pt | 110 |
| proposed | pt | manual_pt, regulation_pt, hypertension_pt | 131 |

## Overall

| pipeline | split | queries | recall@1 | recall@3 | recall@5 | recall@10 | precision@5 | mrr | ndcg@5 | ndcg@10 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| proposed | dev | 72 | 0.650 | 0.783 | 0.833 | 0.858 | 0.360 | 0.747 | 0.758 | 0.767 | 0.100 | 0.333 | 0.050 |
| proposed | test | 72 | 0.675 | 0.775 | 0.825 | 0.917 | 0.378 | 0.759 | 0.767 | 0.799 | 0.083 | 0.417 | 0.083 |
| proposed | all | 144 | 0.662 | 0.779 | 0.829 | 0.887 | 0.369 | 0.753 | 0.762 | 0.783 | 0.092 | 0.375 | 0.067 |

95% bootstrap intervals (split `dev`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| proposed | recall@5 | 0.833 | 0.742 | 0.925 |
| proposed | mrr | 0.747 | 0.649 | 0.846 |
| proposed | ndcg@5 | 0.758 | 0.664 | 0.854 |
| proposed | fnr | 0.050 | 0.000 | 0.117 |
| proposed | fpr | 0.333 | 0.083 | 0.583 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | acronym_identifier | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | conceptual | 6 | 0.833 | 0.528 | 0.605 | 0.167 | - | 0.000 |
| proposed | cross_lingual | 6 | 0.667 | 0.496 | 0.522 | 0.167 | - | 0.167 |
| proposed | factual | 6 | 0.833 | 0.833 | 0.833 | 0.167 | - | 0.000 |
| proposed | misspelled | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | multi_chunk | 6 | 0.833 | 1.000 | 0.871 | 0.000 | - | 0.000 |
| proposed | navigation | 6 | 0.667 | 0.458 | 0.510 | 0.167 | - | 0.167 |
| proposed | out_of_context | 6 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 6 | - | - | - | - | 0.667 | - |
| proposed | procedural | 6 | 1.000 | 0.917 | 0.938 | 0.000 | - | 0.000 |
| proposed | short_generic | 6 | 0.667 | 0.400 | 0.462 | 0.333 | - | 0.000 |
| proposed | structural | 6 | 0.833 | 0.833 | 0.833 | 0.000 | - | 0.167 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | en | 42 | 0.838 | 0.781 | 0.778 | 0.108 | 0.400 | 0.027 |
| proposed | es | 4 | 0.333 | 0.167 | 0.210 | 0.667 | 1.000 | 0.000 |
| proposed | pt | 26 | 0.900 | 0.770 | 0.802 | 0.000 | 0.167 | 0.100 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 12 | - | - | - | - | 0.333 | - |
| proposed | administrative | 9 | 1.000 | 0.944 | 0.959 | 0.000 | - | 0.000 |
| proposed | financial | 8 | 0.875 | 0.812 | 0.829 | 0.000 | - | 0.125 |
| proposed | legal | 7 | 1.000 | 0.702 | 0.776 | 0.000 | - | 0.000 |
| proposed | medical | 13 | 0.731 | 0.556 | 0.578 | 0.231 | - | 0.000 |
| proposed | scientific | 6 | 0.833 | 0.750 | 0.772 | 0.167 | - | 0.000 |
| proposed | technical | 17 | 0.735 | 0.773 | 0.742 | 0.118 | - | 0.118 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 12 | - | - | - | - | 0.333 | - |
| proposed | en>en | 27 | 0.815 | 0.833 | 0.810 | 0.111 | - | 0.037 |
| proposed | en>en/pt | 7 | 1.000 | 0.702 | 0.776 | 0.000 | - | 0.000 |
| proposed | en>pt | 3 | 0.667 | 0.492 | 0.500 | 0.333 | - | 0.000 |
| proposed | es>es | 3 | 0.333 | 0.167 | 0.210 | 0.667 | - | 0.000 |
| proposed | pt>en | 3 | 0.667 | 0.500 | 0.544 | 0.000 | - | 0.333 |
| proposed | pt>pt | 17 | 0.941 | 0.818 | 0.847 | 0.000 | - | 0.059 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 54 | 0.48 / 0.66 / 0.79 |
| answerable, cross-lingual | 6 | 0.51 / 0.63 / 0.72 |
| unanswerable | 12 | 0.24 / 0.38 / 0.58 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.083 | 0.900 |
| 0.35 | 0.583 | 0.000 | 0.083 | 0.900 |
| 0.40 | 0.500 | 0.000 | 0.083 | 0.900 |
| 0.45 | 0.417 | 0.000 | 0.100 | 0.883 |
| 0.50 | 0.333 | 0.050 | 0.100 | 0.833 |
| 0.55 | 0.250 | 0.083 | 0.083 | 0.825 |
| 0.60 | 0.167 | 0.117 | 0.100 | 0.767 |
| 0.65 | 0.167 | 0.233 | 0.100 | 0.650 |
| 0.70 | 0.167 | 0.367 | 0.117 | 0.508 |
| 0.75 | 0.167 | 0.483 | 0.083 | 0.425 |
| 0.80 | 0.167 | 0.550 | 0.100 | 0.350 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.111 | 0.870 |
| 0.35 | 0.583 | 0.037 | 0.074 | 0.870 |
| 0.40 | 0.417 | 0.074 | 0.074 | 0.833 |
| 0.45 | 0.333 | 0.074 | 0.093 | 0.815 |
| 0.50 | 0.250 | 0.130 | 0.093 | 0.759 |
| 0.55 | 0.167 | 0.204 | 0.093 | 0.694 |
| 0.60 | 0.083 | 0.241 | 0.111 | 0.630 |
| 0.65 | 0.083 | 0.389 | 0.093 | 0.500 |
| 0.70 | 0.000 | 0.611 | 0.074 | 0.306 |
| 0.75 | 0.000 | 0.759 | 0.000 | 0.231 |
| 0.80 | 0.000 | 0.907 | 0.000 | 0.093 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.167 | 0.833 |
| 0.35 | 0.583 | 0.000 | 0.167 | 0.833 |
| 0.40 | 0.417 | 0.000 | 0.167 | 0.833 |
| 0.45 | 0.333 | 0.000 | 0.167 | 0.833 |
| 0.50 | 0.250 | 0.167 | 0.167 | 0.667 |
| 0.55 | 0.167 | 0.333 | 0.000 | 0.667 |
| 0.60 | 0.083 | 0.500 | 0.000 | 0.500 |
| 0.65 | 0.083 | 0.500 | 0.000 | 0.500 |
| 0.70 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 6 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 6 | 4 | 19 | 2 | 0 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.66 | 0.26 | 2. Where personal data are transferred to a third country or |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.58 | 0.49 | 2.3 Measurements Soil water content was measured every week  |
| out_of_context_hard-01 | Como se renova a carta de condução? | 0.50 | - | Capítulo III. Serviços e documentos Artigo 5. Segunda via do |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.27 | 0.61 | Medición del pulso y de la presión arterial, en posición sen |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| proposed | 18 | 27 |

## Answerable queries that found no anchor in the first 5 chunks

**proposed**: 9 of 60

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.68 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-07 | en>en | What is alternate wetting and drying? | 0.54 | top1: Intermittent irrigation and maize yield in smallholder plots: a two-se |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.53 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| cross_lingual-09 | pt>en | Qual é a altura manométrica máxima da bomba? | 0.49 | abstained |
| short_generic-03 | en>en | How to treat hypertension | 0.71 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-11 | es>es | ¿Qué es la hipertensión? | 0.77 | top1: Un sistema renina-angiotensina-aldoesterona hiperactivo que conlleva a |
| structural-07 | en>en | What are the terms of the equipment loan? | 0.49 | abstained |
| navigation-01 | en>en | On which page are the error codes of the pump explained? | 0.66 | top1: Code / Meaning / Action E-03 / Dry run detected / Check the water leve |
| navigation-05 | pt>pt | Em que página está o plano de manutenção? | 0.48 | abstained |
