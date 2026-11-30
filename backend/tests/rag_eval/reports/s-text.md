# Retrieval benchmark: s-text

- Run: 2026-11-30 12:55:08, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `all`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 570 hits, 0 computed.

## Corpus

| pipeline | group | documents | chunks |
|---|---|---|---|
| proposed | en | manual_en, report_en, study_en | 31 |
| proposed | es | hypertension_es, hypertension_en | 145 |
| proposed | legal | gdpr_en, gdpr_pt | 119 |
| proposed | pt | manual_pt, regulation_pt, hypertension_pt | 131 |

## Overall

| pipeline | split | queries | recall@1 | recall@3 | recall@5 | recall@10 | precision@5 | mrr | ndcg@5 | ndcg@10 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| proposed | dev | 72 | 0.628 | 0.792 | 0.808 | 0.842 | 0.339 | 0.736 | 0.744 | 0.755 | 0.133 | 0.250 | 0.050 |
| proposed | test | 72 | 0.642 | 0.758 | 0.842 | 0.875 | 0.410 | 0.737 | 0.758 | 0.768 | 0.100 | 0.333 | 0.050 |
| proposed | all | 144 | 0.635 | 0.775 | 0.825 | 0.858 | 0.375 | 0.736 | 0.751 | 0.762 | 0.117 | 0.292 | 0.050 |

95% bootstrap intervals (split `all`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| proposed | recall@5 | 0.825 | 0.754 | 0.892 |
| proposed | mrr | 0.736 | 0.667 | 0.807 |
| proposed | ndcg@5 | 0.751 | 0.682 | 0.818 |
| proposed | fnr | 0.050 | 0.017 | 0.092 |
| proposed | fpr | 0.292 | 0.125 | 0.458 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | acronym_identifier | 12 | 0.917 | 0.854 | 0.865 | 0.000 | - | 0.083 |
| proposed | conceptual | 12 | 0.750 | 0.697 | 0.699 | 0.167 | - | 0.083 |
| proposed | cross_lingual | 12 | 0.750 | 0.611 | 0.647 | 0.083 | - | 0.167 |
| proposed | factual | 12 | 0.833 | 0.670 | 0.700 | 0.167 | - | 0.000 |
| proposed | misspelled | 12 | 0.667 | 0.604 | 0.619 | 0.250 | - | 0.083 |
| proposed | multi_chunk | 12 | 0.917 | 0.882 | 0.851 | 0.000 | - | 0.000 |
| proposed | navigation | 12 | 0.917 | 0.792 | 0.824 | 0.083 | - | 0.000 |
| proposed | out_of_context | 12 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 12 | - | - | - | - | 0.583 | - |
| proposed | procedural | 12 | 0.917 | 0.787 | 0.813 | 0.083 | - | 0.000 |
| proposed | short_generic | 12 | 0.667 | 0.550 | 0.574 | 0.333 | - | 0.000 |
| proposed | structural | 12 | 0.917 | 0.917 | 0.917 | 0.000 | - | 0.083 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | en | 75 | 0.833 | 0.748 | 0.759 | 0.095 | 0.500 | 0.063 |
| proposed | es | 10 | 0.750 | 0.701 | 0.704 | 0.250 | 0.500 | 0.000 |
| proposed | pt | 59 | 0.827 | 0.727 | 0.748 | 0.122 | 0.000 | 0.041 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 24 | - | - | - | - | 0.292 | - |
| proposed | administrative | 18 | 1.000 | 0.972 | 0.979 | 0.000 | - | 0.000 |
| proposed | financial | 13 | 0.769 | 0.692 | 0.706 | 0.000 | - | 0.231 |
| proposed | legal | 14 | 0.893 | 0.683 | 0.721 | 0.071 | - | 0.000 |
| proposed | medical | 26 | 0.750 | 0.668 | 0.676 | 0.231 | - | 0.000 |
| proposed | scientific | 10 | 0.900 | 0.775 | 0.801 | 0.100 | - | 0.000 |
| proposed | technical | 39 | 0.769 | 0.697 | 0.708 | 0.154 | - | 0.077 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| proposed | - | 24 | - | - | - | - | 0.292 | - |
| proposed | en>en | 49 | 0.847 | 0.774 | 0.782 | 0.082 | - | 0.061 |
| proposed | en>en/pt | 8 | 0.875 | 0.733 | 0.752 | 0.125 | - | 0.000 |
| proposed | en>pt | 6 | 0.667 | 0.556 | 0.583 | 0.167 | - | 0.167 |
| proposed | es>es | 8 | 0.750 | 0.701 | 0.704 | 0.250 | - | 0.000 |
| proposed | pt>en | 6 | 0.833 | 0.667 | 0.710 | 0.000 | - | 0.167 |
| proposed | pt>en/pt | 6 | 0.917 | 0.617 | 0.680 | 0.000 | - | 0.000 |
| proposed | pt>pt | 37 | 0.811 | 0.754 | 0.766 | 0.162 | - | 0.027 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 108 | 0.48 / 0.67 / 0.80 |
| answerable, cross-lingual | 12 | 0.49 / 0.57 / 0.72 |
| unanswerable | 24 | 0.20 / 0.36 / 0.57 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.625 | 0.000 | 0.100 | 0.892 |
| 0.35 | 0.542 | 0.000 | 0.092 | 0.900 |
| 0.40 | 0.500 | 0.008 | 0.083 | 0.900 |
| 0.45 | 0.458 | 0.025 | 0.100 | 0.871 |
| 0.50 | 0.292 | 0.050 | 0.117 | 0.825 |
| 0.55 | 0.250 | 0.075 | 0.125 | 0.785 |
| 0.60 | 0.167 | 0.142 | 0.142 | 0.706 |
| 0.65 | 0.125 | 0.225 | 0.125 | 0.635 |
| 0.70 | 0.125 | 0.392 | 0.100 | 0.496 |
| 0.75 | 0.125 | 0.467 | 0.092 | 0.438 |
| 0.80 | 0.125 | 0.508 | 0.075 | 0.412 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.625 | 0.000 | 0.102 | 0.889 |
| 0.35 | 0.500 | 0.000 | 0.111 | 0.880 |
| 0.40 | 0.417 | 0.037 | 0.093 | 0.861 |
| 0.45 | 0.375 | 0.083 | 0.102 | 0.810 |
| 0.50 | 0.208 | 0.130 | 0.120 | 0.741 |
| 0.55 | 0.167 | 0.139 | 0.148 | 0.696 |
| 0.60 | 0.083 | 0.259 | 0.148 | 0.580 |
| 0.65 | 0.000 | 0.398 | 0.130 | 0.455 |
| 0.70 | 0.000 | 0.648 | 0.065 | 0.278 |
| 0.75 | 0.000 | 0.778 | 0.028 | 0.194 |
| 0.80 | 0.000 | 0.917 | 0.000 | 0.083 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.625 | 0.000 | 0.083 | 0.917 |
| 0.35 | 0.500 | 0.000 | 0.083 | 0.917 |
| 0.40 | 0.417 | 0.000 | 0.083 | 0.917 |
| 0.45 | 0.375 | 0.083 | 0.083 | 0.833 |
| 0.50 | 0.208 | 0.167 | 0.083 | 0.750 |
| 0.55 | 0.167 | 0.333 | 0.000 | 0.667 |
| 0.60 | 0.083 | 0.583 | 0.000 | 0.417 |
| 0.65 | 0.000 | 0.583 | 0.000 | 0.417 |
| 0.70 | 0.000 | 0.667 | 0.083 | 0.250 |
| 0.75 | 0.000 | 0.917 | 0.083 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 12 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 12 | 7 | 25 | 3 | 1 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.62 | 0.27 | Article 17. Right to erasure (‘right to be forgotten’) 1. Th |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.61 | 0.41 | Intermittent irrigation and maize yield Synthetic test docum |
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.57 | 0.19 | Regulation (EU) 2016/679, selected articles GDPR excerpt Pag |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.57 | 0.38 | Northwind Rural Credit Cooperative, Annual Report 2023 Synth |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.54 | 0.33 | 4.2 Liquidity Liquid assets were 24 percent of member deposi |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.32 | 0.61 | Until the 1990s, systolic hypertension was defined as systol |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.24 | 0.61 | Medición del pulso y de la presión arterial, en posición sen |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| proposed | 18 | 27 |

## Answerable queries that found no anchor in the first 5 chunks

**proposed**: 20 of 120

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-06 | pt>pt | Qual é a garantia da bomba AquaSol? | 0.70 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.77 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-03 | en>en/pt | Who is a processor under the regulation? | 0.64 | top1:  (b) as regards a processor with establishments in more than one Memb |
| conceptual-07 | en>en | What is alternate wetting and drying? | 0.57 | top1: Intermittent irrigation and maize yield Synthetic test document Page 1 |
| conceptual-08 | en>en | What does an unqualified audit opinion mean? | 0.49 | abstained |
| procedural-12 | es>es | ¿Cómo se debe colocar el manguito para medir la presión arte | 0.77 | top1: Hipertensión arterial Fuente: Wikipedia, CC BY-SA 4.0 Página 10 El pro |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.66 | top1: AquaSol SP-4000 manual Synthetic test document Page 2 1. Introduction  |
| misspelled-05 | en>en | What was the capitl adequacy ration at the end of 2023? | 0.49 | abstained |
| misspelled-09 | pt>pt | Cmo troco o filtro de entrda da bomba? | 0.64 | top1: E-40 Interruptor de bóia aberto Verifique o interruptor de bóia FS-30  |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.63 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| acronym_identifier-06 | pt>pt | Qual é o significado do erro E-40? | 0.40 | abstained |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.53 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 2 1. Introd |
| cross_lingual-04 | en>pt | What does error E-17 mean on the controller? | 0.45 | abstained |
| cross_lingual-09 | pt>en | Qual é a altura manométrica máxima da bomba? | 0.49 | abstained |
| short_generic-03 | en>en | How to treat hypertension | 0.69 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-06 | en>en | hypertension stages | 0.69 | top1: Hypertension, defined as elevated blood pressure over several visits,  |
| short_generic-07 | pt>pt | O que é hipertensão? | 0.79 | top1: Hipertensão arterial Fonte: Wikipédia, CC BY-SA 4.0 Página 16 Conscien |
| short_generic-09 | pt>pt | Tratamento da hipertensão | 0.70 | top1: Tratamento Alterações no estilo de vida A primeira forma do tratamento |
| structural-07 | en>en | What are the terms of the equipment loan? | 0.42 | abstained |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.41 | top1:  Passo 6. Instale o interruptor de bóia FS-30 no depósito, 20 cm abai |
