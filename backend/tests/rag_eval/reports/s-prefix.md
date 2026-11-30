# Retrieval benchmark: s-prefix

- Run: 2026-11-30 12:51:23, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `all`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 555 hits, 0 computed.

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

95% bootstrap intervals (split `all`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| proposed | recall@5 | 0.829 | 0.758 | 0.892 |
| proposed | mrr | 0.753 | 0.683 | 0.820 |
| proposed | ndcg@5 | 0.762 | 0.694 | 0.829 |
| proposed | fnr | 0.067 | 0.025 | 0.117 |
| proposed | fpr | 0.375 | 0.208 | 0.583 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | acronym_identifier | 12 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | conceptual | 12 | 0.833 | 0.625 | 0.678 | 0.083 | - | 0.083 |
| proposed | cross_lingual | 12 | 0.750 | 0.623 | 0.647 | 0.083 | - | 0.167 |
| proposed | factual | 12 | 0.750 | 0.736 | 0.719 | 0.250 | - | 0.000 |
| proposed | misspelled | 12 | 0.833 | 0.728 | 0.735 | 0.167 | - | 0.000 |
| proposed | multi_chunk | 12 | 0.875 | 0.878 | 0.836 | 0.000 | - | 0.000 |
| proposed | navigation | 12 | 0.750 | 0.646 | 0.672 | 0.083 | - | 0.167 |
| proposed | out_of_context | 12 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 12 | - | - | - | - | 0.750 | - |
| proposed | procedural | 12 | 1.000 | 0.958 | 0.969 | 0.000 | - | 0.000 |
| proposed | short_generic | 12 | 0.750 | 0.584 | 0.617 | 0.250 | - | 0.000 |
| proposed | structural | 12 | 0.750 | 0.750 | 0.750 | 0.000 | - | 0.250 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | en | 75 | 0.810 | 0.771 | 0.765 | 0.111 | 0.500 | 0.063 |
| proposed | es | 10 | 0.750 | 0.625 | 0.658 | 0.250 | 0.500 | 0.000 |
| proposed | pt | 59 | 0.867 | 0.751 | 0.775 | 0.041 | 0.200 | 0.082 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 24 | - | - | - | - | 0.375 | - |
| proposed | administrative | 18 | 1.000 | 0.928 | 0.945 | 0.000 | - | 0.000 |
| proposed | financial | 13 | 0.846 | 0.769 | 0.789 | 0.000 | - | 0.154 |
| proposed | legal | 14 | 0.964 | 0.711 | 0.771 | 0.000 | - | 0.000 |
| proposed | medical | 26 | 0.827 | 0.699 | 0.720 | 0.154 | - | 0.000 |
| proposed | scientific | 10 | 0.900 | 0.775 | 0.806 | 0.100 | - | 0.000 |
| proposed | technical | 39 | 0.679 | 0.712 | 0.682 | 0.154 | - | 0.154 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 24 | - | - | - | - | 0.375 | - |
| proposed | en>en | 49 | 0.796 | 0.799 | 0.781 | 0.122 | - | 0.061 |
| proposed | en>en/pt | 8 | 1.000 | 0.740 | 0.804 | 0.000 | - | 0.000 |
| proposed | en>pt | 6 | 0.667 | 0.579 | 0.583 | 0.167 | - | 0.167 |
| proposed | es>es | 8 | 0.750 | 0.625 | 0.658 | 0.250 | - | 0.000 |
| proposed | pt>en | 6 | 0.833 | 0.667 | 0.710 | 0.000 | - | 0.167 |
| proposed | pt>en/pt | 6 | 0.917 | 0.672 | 0.728 | 0.000 | - | 0.000 |
| proposed | pt>pt | 37 | 0.865 | 0.777 | 0.794 | 0.054 | - | 0.081 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 108 | 0.47 / 0.67 / 0.79 |
| answerable, cross-lingual | 12 | 0.49 / 0.57 / 0.71 |
| unanswerable | 24 | 0.21 / 0.36 / 0.57 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.667 | 0.000 | 0.083 | 0.904 |
| 0.35 | 0.542 | 0.000 | 0.083 | 0.904 |
| 0.40 | 0.500 | 0.025 | 0.092 | 0.871 |
| 0.45 | 0.458 | 0.042 | 0.092 | 0.854 |
| 0.50 | 0.375 | 0.067 | 0.092 | 0.829 |
| 0.55 | 0.250 | 0.100 | 0.083 | 0.808 |
| 0.60 | 0.125 | 0.167 | 0.108 | 0.717 |
| 0.65 | 0.125 | 0.275 | 0.092 | 0.625 |
| 0.70 | 0.125 | 0.392 | 0.083 | 0.517 |
| 0.75 | 0.125 | 0.467 | 0.058 | 0.463 |
| 0.80 | 0.125 | 0.517 | 0.083 | 0.396 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.667 | 0.000 | 0.102 | 0.884 |
| 0.35 | 0.500 | 0.028 | 0.083 | 0.875 |
| 0.40 | 0.417 | 0.065 | 0.093 | 0.829 |
| 0.45 | 0.375 | 0.093 | 0.093 | 0.801 |
| 0.50 | 0.292 | 0.130 | 0.093 | 0.764 |
| 0.55 | 0.167 | 0.167 | 0.102 | 0.722 |
| 0.60 | 0.042 | 0.278 | 0.120 | 0.593 |
| 0.65 | 0.042 | 0.407 | 0.093 | 0.491 |
| 0.70 | 0.000 | 0.593 | 0.074 | 0.324 |
| 0.75 | 0.000 | 0.750 | 0.009 | 0.231 |
| 0.80 | 0.000 | 0.917 | 0.019 | 0.065 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.667 | 0.000 | 0.083 | 0.917 |
| 0.35 | 0.500 | 0.000 | 0.083 | 0.917 |
| 0.40 | 0.417 | 0.083 | 0.083 | 0.833 |
| 0.45 | 0.375 | 0.083 | 0.083 | 0.833 |
| 0.50 | 0.292 | 0.167 | 0.083 | 0.750 |
| 0.55 | 0.167 | 0.417 | 0.000 | 0.583 |
| 0.60 | 0.042 | 0.583 | 0.000 | 0.417 |
| 0.65 | 0.042 | 0.583 | 0.000 | 0.417 |
| 0.70 | 0.000 | 0.833 | 0.000 | 0.167 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 12 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 12 | 9 | 27 | 3 | 0 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.66 | 0.26 | 2. Where personal data are transferred to a third country or |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.58 | 0.49 | 2.3 Measurements Soil water content was measured every week  |
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.56 | 0.18 | 4. When assessing whether consent is freely given, utmost ac |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.55 | 0.35 | 3.3 Credit risk Credit risk is managed through the credit co |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.55 | 0.23 | 1. Message from the Chair 1.1 A year of steady growth In 202 |
| out_of_context_hard-02 | Quanto custa um passaporte? | 0.51 | - | Capítulo III. Serviços e documentos Artigo 5. Segunda via do |
| out_of_context_hard-01 | Como se renova a carta de condução? | 0.50 | - | Capítulo III. Serviços e documentos Artigo 5. Segunda via do |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.30 | 0.60 | Treatment Historically, the treatment for what was called th |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.27 | 0.61 | Medición del pulso y de la presión arterial, en posición sen |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| proposed | 19 | 30 |

## Answerable queries that found no anchor in the first 5 chunks

**proposed**: 19 of 120

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-02 | en>en | How long is the warranty of the AquaSol pump? | 0.76 | top1: 1. Introduction 1.1 Purpose of this manual This manual explains how to |
| factual-06 | pt>pt | Qual é a garantia da bomba AquaSol? | 0.72 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.68 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-07 | en>en | What is alternate wetting and drying? | 0.54 | top1: Intermittent irrigation and maize yield in smallholder plots: a two-se |
| conceptual-08 | en>en | What does an unqualified audit opinion mean? | 0.43 | abstained |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.69 | top1: 1. Introduction 1.1 Purpose of this manual This manual explains how to |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.65 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.53 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| cross_lingual-04 | en>pt | What does error E-17 mean on the controller? | 0.39 | abstained |
| cross_lingual-09 | pt>en | Qual é a altura manométrica máxima da bomba? | 0.49 | abstained |
| short_generic-03 | en>en | How to treat hypertension | 0.71 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-06 | en>en | hypertension stages | 0.71 | top1: Descriptions of hypertension as a disease came, among others, from Tho |
| short_generic-11 | es>es | ¿Qué es la hipertensión? | 0.77 | top1: Un sistema renina-angiotensina-aldoesterona hiperactivo que conlleva a |
| structural-06 | en>en | Which maintenance task is done every month and by whom? | 0.41 | abstained |
| structural-07 | en>en | What are the terms of the equipment loan? | 0.49 | abstained |
| structural-10 | pt>pt | Quem verifica o desgaste do impulsor e de quanto em quanto t | 0.40 | abstained |
| navigation-01 | en>en | On which page are the error codes of the pump explained? | 0.66 | top1: Code / Meaning / Action E-03 / Dry run detected / Check the water leve |
| navigation-05 | pt>pt | Em que página está o plano de manutenção? | 0.48 | abstained |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.39 | abstained |
