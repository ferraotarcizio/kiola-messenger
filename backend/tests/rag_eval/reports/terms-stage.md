# Retrieval benchmark: terms-stage

- Run: 2026-11-30 10:46:15, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `test`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 996 hits, 0 computed.

## Corpus

| pipeline | group | documents | chunks |
|---|---|---|---|
| baseline | en | manual_en, report_en, study_en | 31 |
| baseline | es | hypertension_es, hypertension_en | 145 |
| baseline | legal | gdpr_en, gdpr_pt | 119 |
| baseline | pt | manual_pt, regulation_pt, hypertension_pt | 131 |
| proposed | en | manual_en, report_en, study_en | 31 |
| proposed | es | hypertension_es, hypertension_en | 145 |
| proposed | legal | gdpr_en, gdpr_pt | 119 |
| proposed | pt | manual_pt, regulation_pt, hypertension_pt | 131 |

## Overall

| pipeline | split | queries | recall@1 | recall@3 | recall@5 | recall@10 | precision@5 | mrr | ndcg@5 | ndcg@10 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | dev | 72 | 0.636 | 0.786 | 0.842 | 0.908 | 0.343 | 0.750 | 0.763 | 0.783 | 0.150 | 0.917 | 0.000 |
| baseline | test | 72 | 0.625 | 0.800 | 0.867 | 0.908 | 0.417 | 0.745 | 0.769 | 0.783 | 0.083 | 0.917 | 0.033 |
| baseline | all | 144 | 0.631 | 0.793 | 0.854 | 0.908 | 0.380 | 0.747 | 0.766 | 0.783 | 0.117 | 0.917 | 0.017 |
| proposed | dev | 72 | 0.603 | 0.769 | 0.775 | 0.825 | 0.332 | 0.708 | 0.717 | 0.732 | 0.167 | 0.250 | 0.050 |
| proposed | test | 72 | 0.617 | 0.792 | 0.842 | 0.875 | 0.406 | 0.722 | 0.749 | 0.761 | 0.100 | 0.333 | 0.050 |
| proposed | all | 144 | 0.610 | 0.781 | 0.808 | 0.850 | 0.369 | 0.715 | 0.733 | 0.746 | 0.133 | 0.292 | 0.050 |

95% bootstrap intervals (split `test`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| baseline | recall@5 | 0.867 | 0.775 | 0.942 |
| baseline | mrr | 0.745 | 0.648 | 0.832 |
| baseline | ndcg@5 | 0.769 | 0.679 | 0.853 |
| baseline | fnr | 0.033 | 0.000 | 0.083 |
| baseline | fpr | 0.917 | 0.750 | 1.000 |
| proposed | recall@5 | 0.842 | 0.750 | 0.933 |
| proposed | mrr | 0.722 | 0.626 | 0.815 |
| proposed | ndcg@5 | 0.749 | 0.656 | 0.841 |
| proposed | fnr | 0.050 | 0.000 | 0.117 |
| proposed | fpr | 0.333 | 0.083 | 0.583 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | acronym_identifier | 6 | 0.833 | 0.722 | 0.750 | 0.000 | - | 0.167 |
| baseline | conceptual | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| baseline | cross_lingual | 6 | 1.000 | 0.833 | 0.877 | 0.000 | - | 0.000 |
| baseline | factual | 6 | 1.000 | 0.625 | 0.715 | 0.000 | - | 0.000 |
| baseline | misspelled | 6 | 0.500 | 0.417 | 0.417 | 0.500 | - | 0.000 |
| baseline | multi_chunk | 6 | 0.833 | 0.750 | 0.741 | 0.000 | - | 0.000 |
| baseline | navigation | 6 | 0.833 | 0.667 | 0.710 | 0.000 | - | 0.167 |
| baseline | out_of_context | 6 | - | - | - | - | 1.000 | - |
| baseline | out_of_context_hard | 6 | - | - | - | - | 0.833 | - |
| baseline | procedural | 6 | 0.833 | 0.767 | 0.772 | 0.167 | - | 0.000 |
| baseline | short_generic | 6 | 0.833 | 0.667 | 0.710 | 0.167 | - | 0.000 |
| baseline | structural | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | acronym_identifier | 6 | 0.833 | 0.722 | 0.750 | 0.000 | - | 0.167 |
| proposed | conceptual | 6 | 0.833 | 0.750 | 0.772 | 0.000 | - | 0.167 |
| proposed | cross_lingual | 6 | 0.833 | 0.833 | 0.833 | 0.000 | - | 0.167 |
| proposed | factual | 6 | 0.833 | 0.617 | 0.648 | 0.167 | - | 0.000 |
| proposed | misspelled | 6 | 0.667 | 0.422 | 0.481 | 0.333 | - | 0.000 |
| proposed | multi_chunk | 6 | 0.917 | 0.681 | 0.755 | 0.000 | - | 0.000 |
| proposed | navigation | 6 | 0.833 | 0.667 | 0.710 | 0.167 | - | 0.000 |
| proposed | out_of_context | 6 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 6 | - | - | - | - | 0.667 | - |
| proposed | procedural | 6 | 0.833 | 0.774 | 0.772 | 0.167 | - | 0.000 |
| proposed | short_generic | 6 | 0.833 | 0.750 | 0.772 | 0.167 | - | 0.000 |
| proposed | structural | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | en | 33 | 0.885 | 0.747 | 0.774 | 0.115 | 1.000 | 0.000 |
| baseline | es | 6 | 0.800 | 0.820 | 0.800 | 0.200 | 1.000 | 0.000 |
| baseline | pt | 33 | 0.862 | 0.730 | 0.759 | 0.034 | 0.750 | 0.069 |
| proposed | en | 33 | 0.846 | 0.688 | 0.730 | 0.077 | 0.571 | 0.077 |
| proposed | es | 6 | 0.800 | 0.829 | 0.800 | 0.200 | 0.000 | 0.000 |
| proposed | pt | 33 | 0.845 | 0.733 | 0.757 | 0.103 | 0.000 | 0.034 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 12 | - | - | - | - | 0.917 | - |
| baseline | administrative | 9 | 1.000 | 0.815 | 0.862 | 0.000 | - | 0.000 |
| baseline | financial | 5 | 1.000 | 0.900 | 0.926 | 0.000 | - | 0.000 |
| baseline | legal | 7 | 0.929 | 0.690 | 0.742 | 0.000 | - | 0.000 |
| baseline | medical | 13 | 0.808 | 0.719 | 0.733 | 0.154 | - | 0.000 |
| baseline | scientific | 4 | 0.750 | 0.792 | 0.750 | 0.250 | - | 0.000 |
| baseline | technical | 22 | 0.818 | 0.705 | 0.729 | 0.091 | - | 0.091 |
| proposed | - | 12 | - | - | - | - | 0.333 | - |
| proposed | administrative | 9 | 1.000 | 0.926 | 0.944 | 0.000 | - | 0.000 |
| proposed | financial | 5 | 0.800 | 0.700 | 0.726 | 0.000 | - | 0.200 |
| proposed | legal | 7 | 0.929 | 0.631 | 0.699 | 0.000 | - | 0.000 |
| proposed | medical | 13 | 0.846 | 0.767 | 0.785 | 0.154 | - | 0.000 |
| proposed | scientific | 4 | 1.000 | 0.800 | 0.847 | 0.000 | - | 0.000 |
| proposed | technical | 22 | 0.727 | 0.630 | 0.652 | 0.182 | - | 0.091 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 12 | - | - | - | - | 0.917 | - |
| baseline | en>en | 22 | 0.864 | 0.746 | 0.767 | 0.136 | - | 0.000 |
| baseline | en>en/pt | 1 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| baseline | en>pt | 3 | 1.000 | 0.667 | 0.754 | 0.000 | - | 0.000 |
| baseline | es>es | 5 | 0.800 | 0.820 | 0.800 | 0.200 | - | 0.000 |
| baseline | pt>en | 3 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| baseline | pt>en/pt | 6 | 0.917 | 0.639 | 0.699 | 0.000 | - | 0.000 |
| baseline | pt>pt | 20 | 0.825 | 0.717 | 0.741 | 0.050 | - | 0.100 |
| proposed | - | 12 | - | - | - | - | 0.333 | - |
| proposed | en>en | 22 | 0.864 | 0.677 | 0.727 | 0.091 | - | 0.045 |
| proposed | en>en/pt | 1 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | en>pt | 3 | 0.667 | 0.667 | 0.667 | 0.000 | - | 0.333 |
| proposed | es>es | 5 | 0.800 | 0.829 | 0.800 | 0.200 | - | 0.000 |
| proposed | pt>en | 3 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | pt>en/pt | 6 | 0.917 | 0.569 | 0.649 | 0.000 | - | 0.000 |
| proposed | pt>pt | 20 | 0.800 | 0.742 | 0.754 | 0.150 | - | 0.050 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**baseline**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 54 | 0.50 / 0.67 / 0.79 |
| answerable, cross-lingual | 6 | 0.50 / 0.57 / 0.71 |
| unanswerable | 12 | 0.19 / 0.33 / 0.56 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.35 | 1.000 | 0.000 | 0.100 | 0.883 |
| 0.40 | 1.000 | 0.017 | 0.083 | 0.883 |
| 0.45 | 1.000 | 0.033 | 0.083 | 0.867 |
| 0.50 | 0.917 | 0.033 | 0.083 | 0.867 |
| 0.55 | 0.833 | 0.033 | 0.117 | 0.833 |
| 0.60 | 0.750 | 0.100 | 0.200 | 0.692 |
| 0.65 | 0.750 | 0.133 | 0.233 | 0.617 |
| 0.70 | 0.750 | 0.200 | 0.217 | 0.575 |
| 0.75 | 0.750 | 0.250 | 0.217 | 0.525 |
| 0.80 | 0.750 | 0.267 | 0.217 | 0.508 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.583 | 0.000 | 0.130 | 0.861 |
| 0.35 | 0.417 | 0.000 | 0.130 | 0.852 |
| 0.40 | 0.417 | 0.037 | 0.074 | 0.870 |
| 0.45 | 0.417 | 0.074 | 0.074 | 0.843 |
| 0.50 | 0.250 | 0.111 | 0.074 | 0.796 |
| 0.55 | 0.167 | 0.130 | 0.130 | 0.722 |
| 0.60 | 0.000 | 0.259 | 0.148 | 0.583 |
| 0.65 | 0.000 | 0.426 | 0.167 | 0.389 |
| 0.70 | 0.000 | 0.630 | 0.111 | 0.259 |
| 0.75 | 0.000 | 0.796 | 0.037 | 0.167 |
| 0.80 | 0.000 | 0.926 | 0.000 | 0.074 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.583 | 0.000 | 0.000 | 1.000 |
| 0.35 | 0.417 | 0.000 | 0.000 | 1.000 |
| 0.40 | 0.417 | 0.000 | 0.000 | 1.000 |
| 0.45 | 0.417 | 0.167 | 0.000 | 0.833 |
| 0.50 | 0.250 | 0.167 | 0.000 | 0.833 |
| 0.55 | 0.167 | 0.167 | 0.000 | 0.833 |
| 0.60 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.65 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.70 | 0.000 | 0.667 | 0.167 | 0.167 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 54 | 0.50 / 0.67 / 0.79 |
| answerable, cross-lingual | 6 | 0.50 / 0.57 / 0.71 |
| unanswerable | 12 | 0.19 / 0.33 / 0.56 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.583 | 0.000 | 0.117 | 0.875 |
| 0.35 | 0.500 | 0.000 | 0.117 | 0.875 |
| 0.40 | 0.500 | 0.017 | 0.083 | 0.892 |
| 0.45 | 0.500 | 0.033 | 0.100 | 0.867 |
| 0.50 | 0.333 | 0.050 | 0.100 | 0.842 |
| 0.55 | 0.250 | 0.067 | 0.133 | 0.792 |
| 0.60 | 0.083 | 0.183 | 0.167 | 0.650 |
| 0.65 | 0.083 | 0.300 | 0.150 | 0.542 |
| 0.70 | 0.083 | 0.433 | 0.100 | 0.450 |
| 0.75 | 0.083 | 0.500 | 0.083 | 0.408 |
| 0.80 | 0.083 | 0.517 | 0.067 | 0.408 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.583 | 0.000 | 0.130 | 0.861 |
| 0.35 | 0.417 | 0.000 | 0.148 | 0.843 |
| 0.40 | 0.417 | 0.037 | 0.093 | 0.861 |
| 0.45 | 0.417 | 0.074 | 0.093 | 0.833 |
| 0.50 | 0.250 | 0.111 | 0.093 | 0.787 |
| 0.55 | 0.167 | 0.130 | 0.130 | 0.731 |
| 0.60 | 0.000 | 0.259 | 0.148 | 0.593 |
| 0.65 | 0.000 | 0.426 | 0.167 | 0.398 |
| 0.70 | 0.000 | 0.630 | 0.093 | 0.269 |
| 0.75 | 0.000 | 0.796 | 0.037 | 0.167 |
| 0.80 | 0.000 | 0.926 | 0.000 | 0.074 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.583 | 0.000 | 0.000 | 1.000 |
| 0.35 | 0.417 | 0.000 | 0.000 | 1.000 |
| 0.40 | 0.417 | 0.000 | 0.000 | 1.000 |
| 0.45 | 0.417 | 0.167 | 0.000 | 0.833 |
| 0.50 | 0.250 | 0.167 | 0.000 | 0.833 |
| 0.55 | 0.167 | 0.167 | 0.000 | 0.833 |
| 0.60 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.65 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.70 | 0.000 | 0.667 | 0.167 | 0.167 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**baseline**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 6 | 6 | 0 | 15 | 0 |
| out_of_context_hard | 6 | 5 | 7 | 2 | 1 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.57 | 0.15 | Regulation (EU) 2016/679, selected articles GDPR excerpt Pag |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.57 | 0.73 | Northwind Rural Credit Cooperative, Annual Report 2023 Synth |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.54 | 0.58 | 4.2 Liquidity Liquid assets were 24 percent of member deposi |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.32 | 0.65 | Until the 1990s, systolic hypertension was defined as systol |
| out_of_context-02 | Qual é a capital da Austrália? | 0.23 | 1.00 | A idade mínima de inclusão no estudo foi >= 18 anos e a máxi |
| out_of_context-04 | Qual é a cotação do bitcoin hoje? | 0.20 | 0.64 | Anomalias de funcionamento do sistema nervoso simpático (SNS |
| out_of_context-12 | ¿Cuál es la capital de Francia? | 0.19 | 0.65 | Cerca de un tercio de la población adulta de los países desa |
| out_of_context-10 | What is the prison sentence for theft? | 0.18 | 0.72 |  (b) collected for specified, explicit and legitimate purpo |
| out_of_context-08 | How tall is Mount Everest? | 0.16 | 1.00 | 2. Product description 2.1 Components The delivery contains  |
| out_of_context_hard-02 | Quanto custa um passaporte? | 0.09 | 1.00 | Quanto aos bloqueadores dos canais de cálcio, o seu uso deve |
| out_of_context-06 | Who painted the Mona Lisa? | 0.02 | 1.00 | 4. Maintenance 4.1 Maintenance schedule Task Interval Who Cl |

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 6 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 6 | 4 | 8 | 1 | 0 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.57 | 0.19 | Regulation (EU) 2016/679, selected articles GDPR excerpt Pag |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.57 | 0.38 | Northwind Rural Credit Cooperative, Annual Report 2023 Synth |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.54 | 0.33 | 4.2 Liquidity Liquid assets were 24 percent of member deposi |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.32 | 0.61 | Until the 1990s, systolic hypertension was defined as systol |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| baseline | 17 | 30 |
| proposed | 18 | 28 |

## Answerable queries that found no anchor in the first 5 chunks

**baseline**: 7 of 60

| query | pair | question | top cos | result |
|---|---|---|---|---|
| procedural-12 | es>es | ¿Cómo se debe colocar el manguito para medir la presión arte | 0.77 | top1: Medición del pulso y de la presión arterial, en posición sentada y des |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.66 | top1: AquaSol SP-4000 manual Synthetic test document Page 2 1. Introduction  |
| misspelled-04 | en>en | Wich irigation regime saved the most watter? | 0.62 | top1: 4. Discussion The small difference between T1 and T2 agrees with earli |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.63 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| acronym_identifier-06 | pt>pt | Qual é o significado do erro E-40? | 0.40 | abstained |
| short_generic-06 | en>en | hypertension stages | 0.69 | top1: Pregnancy Hypertension occurs in approximately 8–10% of pregnancies. T |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.41 | abstained |

**proposed**: 9 of 60

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-06 | pt>pt | Qual é a garantia da bomba AquaSol? | 0.70 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| conceptual-08 | en>en | What does an unqualified audit opinion mean? | 0.49 | abstained |
| procedural-12 | es>es | ¿Cómo se debe colocar el manguito para medir la presión arte | 0.77 | top1: Medición del pulso y de la presión arterial, en posición sentada y des |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.66 | top1: AquaSol SP-4000 manual Synthetic test document Page 2 1. Introduction  |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.63 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| acronym_identifier-06 | pt>pt | Qual é o significado do erro E-40? | 0.40 | abstained |
| cross_lingual-04 | en>pt | What does error E-17 mean on the controller? | 0.45 | abstained |
| short_generic-06 | en>en | hypertension stages | 0.69 | top1: Pregnancy Hypertension occurs in approximately 8–10% of pregnancies. T |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.41 | top1:  Passo 6. Instale o interruptor de bóia FS-30 no depósito, 20 cm abai |
