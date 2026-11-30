# Retrieval benchmark: final

- Run: 2026-11-30 15:01:47, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `all`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 981 hits, 0 computed.

## Corpus

| pipeline | group | documents | chunks |
|---|---|---|---|
| baseline | en | manual_en, report_en, study_en | 31 |
| baseline | es | hypertension_es, hypertension_en | 145 |
| baseline | legal | gdpr_en, gdpr_pt | 119 |
| baseline | pt | manual_pt, regulation_pt, hypertension_pt | 131 |
| proposed | en | manual_en, report_en, study_en | 28 |
| proposed | es | hypertension_es, hypertension_en | 142 |
| proposed | legal | gdpr_en, gdpr_pt | 110 |
| proposed | pt | manual_pt, regulation_pt, hypertension_pt | 131 |

## Overall

| pipeline | split | queries | recall@1 | recall@3 | recall@5 | recall@10 | precision@5 | mrr | ndcg@5 | ndcg@10 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | dev | 72 | 0.636 | 0.786 | 0.842 | 0.908 | 0.343 | 0.750 | 0.763 | 0.783 | 0.150 | 0.917 | 0.000 |
| baseline | test | 72 | 0.625 | 0.800 | 0.867 | 0.908 | 0.417 | 0.745 | 0.769 | 0.783 | 0.083 | 0.917 | 0.033 |
| baseline | all | 144 | 0.631 | 0.793 | 0.854 | 0.908 | 0.380 | 0.747 | 0.766 | 0.783 | 0.117 | 0.917 | 0.017 |
| proposed | dev | 72 | 0.767 | 0.850 | 0.850 | 0.858 | 0.376 | 0.819 | 0.826 | 0.830 | 0.133 | 0.250 | 0.017 |
| proposed | test | 72 | 0.675 | 0.842 | 0.858 | 0.867 | 0.398 | 0.768 | 0.789 | 0.792 | 0.067 | 0.417 | 0.067 |
| proposed | all | 144 | 0.721 | 0.846 | 0.854 | 0.863 | 0.387 | 0.794 | 0.807 | 0.811 | 0.100 | 0.333 | 0.042 |

95% bootstrap intervals (split `all`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| baseline | recall@5 | 0.854 | 0.792 | 0.912 |
| baseline | mrr | 0.747 | 0.680 | 0.809 |
| baseline | ndcg@5 | 0.766 | 0.700 | 0.826 |
| baseline | fnr | 0.017 | 0.000 | 0.042 |
| baseline | fpr | 0.917 | 0.792 | 1.000 |
| proposed | recall@5 | 0.854 | 0.783 | 0.917 |
| proposed | mrr | 0.794 | 0.722 | 0.854 |
| proposed | ndcg@5 | 0.807 | 0.740 | 0.869 |
| proposed | fnr | 0.042 | 0.008 | 0.083 |
| proposed | fpr | 0.333 | 0.167 | 0.500 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | acronym_identifier | 12 | 0.917 | 0.861 | 0.869 | 0.000 | - | 0.083 |
| baseline | conceptual | 12 | 0.833 | 0.787 | 0.782 | 0.167 | - | 0.000 |
| baseline | cross_lingual | 12 | 0.833 | 0.688 | 0.724 | 0.167 | - | 0.000 |
| baseline | factual | 12 | 0.917 | 0.688 | 0.744 | 0.083 | - | 0.000 |
| baseline | misspelled | 12 | 0.750 | 0.604 | 0.630 | 0.250 | - | 0.000 |
| baseline | multi_chunk | 12 | 0.875 | 0.833 | 0.813 | 0.000 | - | 0.000 |
| baseline | navigation | 12 | 0.917 | 0.708 | 0.763 | 0.000 | - | 0.083 |
| baseline | out_of_context | 12 | - | - | - | - | 1.000 | - |
| baseline | out_of_context_hard | 12 | - | - | - | - | 0.833 | - |
| baseline | procedural | 12 | 0.917 | 0.786 | 0.813 | 0.083 | - | 0.000 |
| baseline | short_generic | 12 | 0.583 | 0.519 | 0.522 | 0.417 | - | 0.000 |
| baseline | structural | 12 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | acronym_identifier | 12 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | conceptual | 12 | 0.833 | 0.708 | 0.741 | 0.083 | - | 0.083 |
| proposed | cross_lingual | 12 | 0.833 | 0.792 | 0.803 | 0.083 | - | 0.083 |
| proposed | factual | 12 | 0.917 | 0.778 | 0.813 | 0.083 | - | 0.000 |
| proposed | misspelled | 12 | 0.833 | 0.771 | 0.786 | 0.167 | - | 0.000 |
| proposed | multi_chunk | 12 | 0.792 | 0.748 | 0.743 | 0.167 | - | 0.000 |
| proposed | navigation | 12 | 0.750 | 0.694 | 0.708 | 0.167 | - | 0.083 |
| proposed | out_of_context | 12 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 12 | - | - | - | - | 0.667 | - |
| proposed | procedural | 12 | 1.000 | 0.958 | 0.969 | 0.000 | - | 0.000 |
| proposed | short_generic | 12 | 0.750 | 0.653 | 0.678 | 0.250 | - | 0.000 |
| proposed | structural | 12 | 0.833 | 0.833 | 0.833 | 0.000 | - | 0.167 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | en | 75 | 0.881 | 0.772 | 0.789 | 0.111 | 1.000 | 0.000 |
| baseline | es | 10 | 0.625 | 0.650 | 0.625 | 0.375 | 1.000 | 0.000 |
| baseline | pt | 59 | 0.857 | 0.732 | 0.759 | 0.082 | 0.800 | 0.041 |
| proposed | en | 75 | 0.857 | 0.787 | 0.803 | 0.111 | 0.500 | 0.032 |
| proposed | es | 10 | 0.875 | 0.750 | 0.783 | 0.125 | 0.500 | 0.000 |
| proposed | pt | 59 | 0.847 | 0.810 | 0.818 | 0.082 | 0.100 | 0.061 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 24 | - | - | - | - | 0.917 | - |
| baseline | administrative | 18 | 1.000 | 0.880 | 0.911 | 0.000 | - | 0.000 |
| baseline | financial | 13 | 1.000 | 0.923 | 0.943 | 0.000 | - | 0.000 |
| baseline | legal | 14 | 0.821 | 0.684 | 0.702 | 0.143 | - | 0.000 |
| baseline | medical | 26 | 0.692 | 0.628 | 0.629 | 0.269 | - | 0.000 |
| baseline | scientific | 10 | 0.900 | 0.787 | 0.794 | 0.100 | - | 0.000 |
| baseline | technical | 39 | 0.846 | 0.720 | 0.748 | 0.103 | - | 0.051 |
| proposed | - | 24 | - | - | - | - | 0.333 | - |
| proposed | administrative | 18 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | financial | 13 | 0.923 | 0.885 | 0.889 | 0.000 | - | 0.077 |
| proposed | legal | 14 | 0.929 | 0.857 | 0.876 | 0.071 | - | 0.000 |
| proposed | medical | 26 | 0.788 | 0.704 | 0.719 | 0.192 | - | 0.000 |
| proposed | scientific | 10 | 0.900 | 0.825 | 0.843 | 0.100 | - | 0.000 |
| proposed | technical | 39 | 0.769 | 0.697 | 0.717 | 0.128 | - | 0.103 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 24 | - | - | - | - | 0.917 | - |
| baseline | en>en | 49 | 0.908 | 0.809 | 0.824 | 0.082 | - | 0.000 |
| baseline | en>en/pt | 8 | 0.750 | 0.718 | 0.704 | 0.250 | - | 0.000 |
| baseline | en>pt | 6 | 0.833 | 0.542 | 0.615 | 0.167 | - | 0.000 |
| baseline | es>es | 8 | 0.625 | 0.650 | 0.625 | 0.375 | - | 0.000 |
| baseline | pt>en | 6 | 0.833 | 0.833 | 0.833 | 0.167 | - | 0.000 |
| baseline | pt>en/pt | 6 | 0.917 | 0.639 | 0.699 | 0.000 | - | 0.000 |
| baseline | pt>pt | 37 | 0.851 | 0.731 | 0.757 | 0.081 | - | 0.054 |
| proposed | - | 24 | - | - | - | - | 0.333 | - |
| proposed | en>en | 49 | 0.857 | 0.777 | 0.795 | 0.122 | - | 0.020 |
| proposed | en>en/pt | 8 | 1.000 | 0.938 | 0.954 | 0.000 | - | 0.000 |
| proposed | en>pt | 6 | 0.667 | 0.667 | 0.667 | 0.167 | - | 0.167 |
| proposed | es>es | 8 | 0.875 | 0.750 | 0.783 | 0.125 | - | 0.000 |
| proposed | pt>en | 6 | 1.000 | 0.917 | 0.938 | 0.000 | - | 0.000 |
| proposed | pt>en/pt | 6 | 0.833 | 0.750 | 0.772 | 0.167 | - | 0.000 |
| proposed | pt>pt | 37 | 0.824 | 0.802 | 0.806 | 0.081 | - | 0.081 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**baseline**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 108 | 0.48 / 0.67 / 0.80 |
| answerable, cross-lingual | 12 | 0.49 / 0.57 / 0.72 |
| unanswerable | 24 | 0.20 / 0.36 / 0.57 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.35 | 1.000 | 0.000 | 0.108 | 0.879 |
| 0.40 | 1.000 | 0.008 | 0.100 | 0.879 |
| 0.45 | 1.000 | 0.017 | 0.100 | 0.871 |
| 0.50 | 0.917 | 0.017 | 0.117 | 0.854 |
| 0.55 | 0.875 | 0.025 | 0.142 | 0.814 |
| 0.60 | 0.833 | 0.067 | 0.175 | 0.743 |
| 0.65 | 0.792 | 0.100 | 0.192 | 0.689 |
| 0.70 | 0.792 | 0.183 | 0.200 | 0.604 |
| 0.75 | 0.792 | 0.225 | 0.225 | 0.542 |
| 0.80 | 0.792 | 0.250 | 0.233 | 0.508 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.625 | 0.000 | 0.130 | 0.861 |
| 0.35 | 0.500 | 0.000 | 0.130 | 0.856 |
| 0.40 | 0.417 | 0.037 | 0.102 | 0.847 |
| 0.45 | 0.375 | 0.083 | 0.111 | 0.796 |
| 0.50 | 0.208 | 0.130 | 0.130 | 0.727 |
| 0.55 | 0.167 | 0.139 | 0.167 | 0.673 |
| 0.60 | 0.083 | 0.259 | 0.157 | 0.566 |
| 0.65 | 0.000 | 0.398 | 0.139 | 0.441 |
| 0.70 | 0.000 | 0.648 | 0.074 | 0.273 |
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

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 108 | 0.50 / 0.67 / 0.79 |
| answerable, cross-lingual | 12 | 0.52 / 0.59 / 0.73 |
| unanswerable | 24 | 0.22 / 0.38 / 0.58 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.708 | 0.000 | 0.050 | 0.946 |
| 0.35 | 0.583 | 0.000 | 0.050 | 0.946 |
| 0.40 | 0.500 | 0.000 | 0.067 | 0.929 |
| 0.45 | 0.458 | 0.017 | 0.075 | 0.900 |
| 0.50 | 0.333 | 0.042 | 0.100 | 0.854 |
| 0.55 | 0.292 | 0.083 | 0.117 | 0.792 |
| 0.60 | 0.125 | 0.150 | 0.150 | 0.692 |
| 0.65 | 0.125 | 0.233 | 0.125 | 0.625 |
| 0.70 | 0.125 | 0.400 | 0.100 | 0.487 |
| 0.75 | 0.125 | 0.483 | 0.092 | 0.421 |
| 0.80 | 0.125 | 0.533 | 0.075 | 0.388 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.708 | 0.000 | 0.074 | 0.921 |
| 0.35 | 0.583 | 0.009 | 0.083 | 0.903 |
| 0.40 | 0.417 | 0.028 | 0.083 | 0.884 |
| 0.45 | 0.375 | 0.056 | 0.083 | 0.852 |
| 0.50 | 0.250 | 0.111 | 0.102 | 0.782 |
| 0.55 | 0.208 | 0.139 | 0.120 | 0.731 |
| 0.60 | 0.042 | 0.231 | 0.157 | 0.602 |
| 0.65 | 0.000 | 0.380 | 0.130 | 0.472 |
| 0.70 | 0.000 | 0.657 | 0.056 | 0.273 |
| 0.75 | 0.000 | 0.778 | 0.046 | 0.176 |
| 0.80 | 0.000 | 0.944 | 0.000 | 0.056 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.708 | 0.000 | 0.000 | 1.000 |
| 0.35 | 0.583 | 0.000 | 0.000 | 1.000 |
| 0.40 | 0.417 | 0.000 | 0.083 | 0.917 |
| 0.45 | 0.375 | 0.083 | 0.000 | 0.917 |
| 0.50 | 0.250 | 0.083 | 0.083 | 0.833 |
| 0.55 | 0.208 | 0.333 | 0.083 | 0.583 |
| 0.60 | 0.042 | 0.583 | 0.000 | 0.417 |
| 0.65 | 0.000 | 0.583 | 0.000 | 0.417 |
| 0.70 | 0.000 | 0.750 | 0.000 | 0.250 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**baseline**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 12 | 12 | 0 | 34 | 0 |
| out_of_context_hard | 12 | 10 | 24 | 9 | 2 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.62 | 0.37 | Article 17. Right to erasure (‘right to be forgotten’) 1. Th |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.61 | 0.49 | Intermittent irrigation and maize yield Synthetic test docum |
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.57 | 0.15 | Regulation (EU) 2016/679, selected articles GDPR excerpt Pag |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.57 | 0.73 | Northwind Rural Credit Cooperative, Annual Report 2023 Synth |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.54 | 0.58 | 4.2 Liquidity Liquid assets were 24 percent of member deposi |
| out_of_context_hard-07 | How do I install a wind turbine? | 0.46 | 0.70 |  Disconnect the solar array and wait five minutes before op |
| out_of_context-05 | Como se muda o pneu de um carro? | 0.39 | 0.79 | Noções de hemodinâmica De modo simplificado, a dinâmica do s |
| out_of_context_hard-03 | Qual é o tratamento da tuberculose? | 0.37 | 0.72 | Este método foi defendido por Aulo Cornélio Celso, Galeno e  |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.32 | 0.65 | Until the 1990s, systolic hypertension was defined as systol |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.24 | 1.00 | Medición del pulso y de la presión arterial, en posición sen |
| out_of_context-02 | Qual é a capital da Austrália? | 0.23 | 1.00 | A idade mínima de inclusão no estudo foi >= 18 anos e a máxi |
| out_of_context-03 | Como se faz um bolo de chocolate? | 0.21 | 0.71 |  Passo 1. Prenda a corda de segurança ao olhal de elevação  |

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 12 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 12 | 8 | 25 | 3 | 0 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.64 | - | Artigo 15.o. Direito de acesso do titular dos dados 1. O tit |
| out_of_context_hard-06 | What is the exchange rate risk of the cooperative? | 0.58 | 0.38 | 3.3 Credit risk Credit risk is managed through the credit co |
| out_of_context_hard-10 | What is the minimum age for a child to give consen | 0.57 | 0.18 | 4. When assessing whether consent is freely given, utmost ac |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.56 | 0.41 | Intermittent irrigation and maize yield in smallholder plots |
| out_of_context_hard-08 | How do I open a bank account at the cooperative? | 0.55 | 0.25 | 1. Message from the Chair 1.1 A year of steady growth In 202 |
| out_of_context_hard-02 | Quanto custa um passaporte? | 0.51 | - | Capítulo III. Serviços e documentos Artigo 5. Segunda via do |
| out_of_context_hard-12 | What is the treatment for influenza? | 0.31 | 0.61 | Treatment Historically, the treatment for what was called th |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.24 | 0.61 | Medición del pulso y de la presión arterial, en posición sen |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| baseline | 53 | 73 |
| proposed | 64 | 82 |

## Answerable queries that found no anchor in the first 5 chunks

**baseline**: 16 of 120

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.77 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-01 | en>en/pt | What does the GDPR mean by personal data? | 0.67 | top1: 8. The Commission shall be empowered to adopt delegated acts in accord |
| conceptual-03 | en>en/pt | Who is a processor under the regulation? | 0.64 | top1:  (b) as regards a processor with establishments in more than one Memb |
| procedural-12 | es>es | ¿Cómo se debe colocar el manguito para medir la presión arte | 0.77 | top1: Medición del pulso y de la presión arterial, en posición sentada y des |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.66 | top1: AquaSol SP-4000 manual Synthetic test document Page 2 1. Introduction  |
| misspelled-04 | en>en | Wich irigation regime saved the most watter? | 0.62 | top1: 4. Discussion The small difference between T1 and T2 agrees with earli |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.63 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 1 Bomba de  |
| acronym_identifier-06 | pt>pt | Qual é o significado do erro E-40? | 0.40 | abstained |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.53 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 2 1. Introd |
| cross_lingual-09 | pt>en | Qual é a altura manométrica máxima da bomba? | 0.49 | top1: 4.3 Cleaning the solar panels Clean the panels in the early morning wi |
| short_generic-03 | en>en | How to treat hypertension | 0.69 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-06 | en>en | hypertension stages | 0.69 | top1: Pregnancy Hypertension occurs in approximately 8–10% of pregnancies. T |
| short_generic-07 | pt>pt | O que é hipertensão? | 0.79 | top1: A hipertensão hipercaliémica familiar, conhecida por síndrome de Gordo |
| short_generic-09 | pt>pt | Tratamento da hipertensão | 0.70 | top1: Tratamento Alterações no estilo de vida A primeira forma do tratamento |
| short_generic-11 | es>es | ¿Qué es la hipertensión? | 0.78 | top1: Cerca de un tercio de la población adulta de los países desarrollados  |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.41 | abstained |

**proposed**: 17 of 120

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.77 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-07 | en>en | What is alternate wetting and drying? | 0.56 | top1: 4. Discussion The small difference between T1 and T2 agrees with earli |
| conceptual-08 | en>en | What does an unqualified audit opinion mean? | 0.48 | abstained |
| misspelled-02 | en>en | How long is the warrenty of the AquaSol pomp? | 0.70 | top1: 1. Introduction 1.1 Purpose of this manual This manual explains how to |
| misspelled-10 | pt>pt | Qual e a garntia da bonba AquaSol? | 0.68 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.57 | top1: 3.3 Primeiro arranque Ligue o controlador. A luz verde acende quando a |
| cross_lingual-04 | en>pt | What does error E-17 mean on the controller? | 0.44 | abstained |
| short_generic-03 | en>en | How to treat hypertension | 0.66 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-06 | en>en | hypertension stages | 0.69 | top1: Las guías clínicas del manejo de la hipertensión arterial clasifican l |
| short_generic-09 | pt>pt | Tratamento da hipertensão | 0.68 | top1: A primeira forma do tratamento da hipertensão é idêntica às alterações |
| multi_chunk-10 | pt>en/pt | Quais são os montantes das duas escalas de coimas? | 0.65 | top1: • k) Qualquer outro fator agravante ou atenuante aplicável às circunst |
| multi_chunk-11 | en>en | How is hypertension defined by blood pressure and which life | 0.70 | top1: Lifestyle modifications The first line of treatment for hypertension i |
| structural-10 | pt>pt | Quem verifica o desgaste do impulsor e de quanto em quanto t | 0.50 | abstained |
| structural-11 | pt>pt | Que ação tomar perante o erro E-21 do controlador? | 0.50 | abstained |
| navigation-01 | en>en | On which page are the error codes of the pump explained? | 0.67 | top1: 4.3 Cleaning the solar panels . . . . . . . . . . . . . . . . . . . .  |
| navigation-05 | pt>pt | Em que página está o plano de manutenção? | 0.51 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| navigation-06 | pt>pt | Em que página se explica o primeiro arranque? | 0.44 | abstained |
