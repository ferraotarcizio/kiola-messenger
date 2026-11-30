# Retrieval benchmark: structure-stage

- Run: 2026-11-30 12:29:40, model `Qwen/Qwen3-Embedding-0.6B`, 144 queries, breakdowns over the split `dev`.
- Machine: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.41, 4 CPUs, Python 3.12.16.
- Admission: cosine at least 0.5 or coverage at least 0.6. Up to 10 chunks per query.
- Embedding cache: 659 hits, 322 computed.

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
| proposed | dev | 72 | 0.675 | 0.817 | 0.833 | 0.858 | 0.366 | 0.764 | 0.772 | 0.782 | 0.133 | 0.250 | 0.017 |
| proposed | test | 72 | 0.608 | 0.792 | 0.858 | 0.867 | 0.390 | 0.730 | 0.760 | 0.764 | 0.067 | 0.417 | 0.067 |
| proposed | all | 144 | 0.642 | 0.804 | 0.846 | 0.863 | 0.378 | 0.747 | 0.766 | 0.773 | 0.100 | 0.333 | 0.042 |

95% bootstrap intervals (split `dev`):

| pipeline | metric | mean | low | high |
|---|---|---|---|---|
| baseline | recall@5 | 0.842 | 0.742 | 0.933 |
| baseline | mrr | 0.750 | 0.646 | 0.844 |
| baseline | ndcg@5 | 0.763 | 0.663 | 0.856 |
| baseline | fnr | 0.000 | 0.000 | 0.000 |
| baseline | fpr | 0.917 | 0.750 | 1.000 |
| proposed | recall@5 | 0.833 | 0.742 | 0.917 |
| proposed | mrr | 0.764 | 0.667 | 0.856 |
| proposed | ndcg@5 | 0.772 | 0.680 | 0.861 |
| proposed | fnr | 0.017 | 0.000 | 0.050 |
| proposed | fpr | 0.250 | 0.000 | 0.500 |

## Breakdowns

### By category

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | acronym_identifier | 6 | 1.000 | 1.000 | 0.987 | 0.000 | - | 0.000 |
| baseline | conceptual | 6 | 0.667 | 0.574 | 0.564 | 0.333 | - | 0.000 |
| baseline | cross_lingual | 6 | 0.667 | 0.542 | 0.572 | 0.333 | - | 0.000 |
| baseline | factual | 6 | 0.833 | 0.750 | 0.772 | 0.167 | - | 0.000 |
| baseline | misspelled | 6 | 1.000 | 0.792 | 0.844 | 0.000 | - | 0.000 |
| baseline | multi_chunk | 6 | 0.917 | 0.917 | 0.884 | 0.000 | - | 0.000 |
| baseline | navigation | 6 | 1.000 | 0.750 | 0.815 | 0.000 | - | 0.000 |
| baseline | out_of_context | 6 | - | - | - | - | 1.000 | - |
| baseline | out_of_context_hard | 6 | - | - | - | - | 0.833 | - |
| baseline | procedural | 6 | 1.000 | 0.806 | 0.855 | 0.000 | - | 0.000 |
| baseline | short_generic | 6 | 0.333 | 0.371 | 0.333 | 0.667 | - | 0.000 |
| baseline | structural | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | acronym_identifier | 6 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | conceptual | 6 | 0.667 | 0.500 | 0.522 | 0.333 | - | 0.000 |
| proposed | cross_lingual | 6 | 0.833 | 0.722 | 0.750 | 0.167 | - | 0.000 |
| proposed | factual | 6 | 0.833 | 0.833 | 0.833 | 0.167 | - | 0.000 |
| proposed | misspelled | 6 | 1.000 | 0.889 | 0.917 | 0.000 | - | 0.000 |
| proposed | multi_chunk | 6 | 0.833 | 0.917 | 0.820 | 0.000 | - | 0.000 |
| proposed | navigation | 6 | 0.667 | 0.667 | 0.667 | 0.333 | - | 0.000 |
| proposed | out_of_context | 6 | - | - | - | - | 0.000 | - |
| proposed | out_of_context_hard | 6 | - | - | - | - | 0.500 | - |
| proposed | procedural | 6 | 1.000 | 0.833 | 0.877 | 0.000 | - | 0.000 |
| proposed | short_generic | 6 | 0.667 | 0.450 | 0.503 | 0.333 | - | 0.000 |
| proposed | structural | 6 | 0.833 | 0.833 | 0.833 | 0.000 | - | 0.167 |

### By query language

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | en | 42 | 0.878 | 0.789 | 0.799 | 0.108 | 1.000 | 0.000 |
| baseline | es | 4 | 0.333 | 0.367 | 0.333 | 0.667 | 1.000 | 0.000 |
| baseline | pt | 26 | 0.850 | 0.735 | 0.760 | 0.150 | 0.833 | 0.000 |
| proposed | en | 42 | 0.838 | 0.820 | 0.809 | 0.135 | 0.400 | 0.000 |
| proposed | es | 4 | 0.667 | 0.333 | 0.421 | 0.333 | 1.000 | 0.000 |
| proposed | pt | 26 | 0.850 | 0.727 | 0.757 | 0.100 | 0.000 | 0.050 |

### By domain of the answer

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 12 | - | - | - | - | 0.917 | - |
| baseline | administrative | 9 | 1.000 | 0.944 | 0.959 | 0.000 | - | 0.000 |
| baseline | financial | 8 | 1.000 | 0.938 | 0.954 | 0.000 | - | 0.000 |
| baseline | legal | 7 | 0.714 | 0.678 | 0.662 | 0.286 | - | 0.000 |
| baseline | medical | 13 | 0.577 | 0.537 | 0.524 | 0.385 | - | 0.000 |
| baseline | scientific | 6 | 1.000 | 0.783 | 0.824 | 0.000 | - | 0.000 |
| baseline | technical | 17 | 0.882 | 0.740 | 0.771 | 0.118 | - | 0.000 |
| proposed | - | 12 | - | - | - | - | 0.250 | - |
| proposed | administrative | 9 | 1.000 | 0.944 | 0.959 | 0.000 | - | 0.000 |
| proposed | financial | 8 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | legal | 7 | 0.857 | 0.786 | 0.774 | 0.143 | - | 0.000 |
| proposed | medical | 13 | 0.731 | 0.541 | 0.580 | 0.231 | - | 0.000 |
| proposed | scientific | 6 | 0.833 | 0.833 | 0.833 | 0.167 | - | 0.000 |
| proposed | technical | 17 | 0.735 | 0.696 | 0.691 | 0.176 | - | 0.059 |

### By language pair (question > document)

| pipeline | value | queries | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr |
|---|---|---|---|---|---|---|---|---|
| baseline | - | 12 | - | - | - | - | 0.917 | - |
| baseline | en>en | 27 | 0.944 | 0.859 | 0.871 | 0.037 | - | 0.000 |
| baseline | en>en/pt | 7 | 0.714 | 0.678 | 0.662 | 0.286 | - | 0.000 |
| baseline | en>pt | 3 | 0.667 | 0.417 | 0.477 | 0.333 | - | 0.000 |
| baseline | es>es | 3 | 0.333 | 0.367 | 0.333 | 0.667 | - | 0.000 |
| baseline | pt>en | 3 | 0.667 | 0.667 | 0.667 | 0.333 | - | 0.000 |
| baseline | pt>pt | 17 | 0.882 | 0.748 | 0.776 | 0.118 | - | 0.000 |
| proposed | - | 12 | - | - | - | - | 0.250 | - |
| proposed | en>en | 27 | 0.852 | 0.870 | 0.852 | 0.111 | - | 0.000 |
| proposed | en>en/pt | 7 | 0.857 | 0.786 | 0.774 | 0.143 | - | 0.000 |
| proposed | en>pt | 3 | 0.667 | 0.444 | 0.500 | 0.333 | - | 0.000 |
| proposed | es>es | 3 | 0.667 | 0.333 | 0.421 | 0.333 | - | 0.000 |
| proposed | pt>en | 3 | 1.000 | 1.000 | 1.000 | 0.000 | - | 0.000 |
| proposed | pt>pt | 17 | 0.824 | 0.678 | 0.715 | 0.118 | - | 0.059 |

## Admission thresholds

Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between the answerable and the unanswerable rows is the room that a single threshold has.

**baseline**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 54 | 0.47 / 0.67 / 0.80 |
| answerable, cross-lingual | 6 | 0.51 / 0.62 / 0.73 |
| unanswerable | 12 | 0.25 / 0.39 / 0.60 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.35 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.40 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.45 | 1.000 | 0.000 | 0.117 | 0.875 |
| 0.50 | 0.917 | 0.000 | 0.150 | 0.842 |
| 0.55 | 0.917 | 0.017 | 0.167 | 0.794 |
| 0.60 | 0.917 | 0.033 | 0.150 | 0.794 |
| 0.65 | 0.833 | 0.067 | 0.150 | 0.761 |
| 0.70 | 0.833 | 0.167 | 0.183 | 0.633 |
| 0.75 | 0.833 | 0.200 | 0.233 | 0.558 |
| 0.80 | 0.833 | 0.233 | 0.250 | 0.508 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.667 | 0.000 | 0.130 | 0.861 |
| 0.35 | 0.583 | 0.000 | 0.130 | 0.861 |
| 0.40 | 0.417 | 0.037 | 0.130 | 0.824 |
| 0.45 | 0.333 | 0.093 | 0.148 | 0.750 |
| 0.50 | 0.167 | 0.148 | 0.185 | 0.657 |
| 0.55 | 0.167 | 0.148 | 0.204 | 0.623 |
| 0.60 | 0.167 | 0.259 | 0.167 | 0.549 |
| 0.65 | 0.000 | 0.370 | 0.111 | 0.494 |
| 0.70 | 0.000 | 0.667 | 0.037 | 0.287 |
| 0.75 | 0.000 | 0.759 | 0.019 | 0.222 |
| 0.80 | 0.000 | 0.907 | 0.000 | 0.093 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.667 | 0.000 | 0.167 | 0.833 |
| 0.35 | 0.583 | 0.000 | 0.167 | 0.833 |
| 0.40 | 0.417 | 0.000 | 0.167 | 0.833 |
| 0.45 | 0.333 | 0.000 | 0.167 | 0.833 |
| 0.50 | 0.167 | 0.167 | 0.167 | 0.667 |
| 0.55 | 0.167 | 0.500 | 0.000 | 0.500 |
| 0.60 | 0.167 | 0.500 | 0.000 | 0.500 |
| 0.65 | 0.000 | 0.500 | 0.000 | 0.500 |
| 0.70 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.75 | 0.000 | 0.833 | 0.167 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

**proposed**

| queries | n | p10 / p50 / p90 |
|---|---|---|
| answerable, same language | 54 | 0.51 / 0.66 / 0.80 |
| answerable, cross-lingual | 6 | 0.55 / 0.64 / 0.73 |
| unanswerable | 12 | 0.26 / 0.39 / 0.56 |

Threshold sweep, all queries, coverage gate as in the baseline:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.100 | 0.883 |
| 0.35 | 0.583 | 0.000 | 0.100 | 0.883 |
| 0.40 | 0.500 | 0.000 | 0.117 | 0.867 |
| 0.45 | 0.417 | 0.000 | 0.117 | 0.867 |
| 0.50 | 0.250 | 0.017 | 0.133 | 0.833 |
| 0.55 | 0.250 | 0.067 | 0.133 | 0.783 |
| 0.60 | 0.167 | 0.100 | 0.117 | 0.767 |
| 0.65 | 0.167 | 0.217 | 0.100 | 0.667 |
| 0.70 | 0.167 | 0.400 | 0.100 | 0.492 |
| 0.75 | 0.167 | 0.500 | 0.100 | 0.400 |
| 0.80 | 0.167 | 0.567 | 0.083 | 0.350 |

Threshold sweep, same-language questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.130 | 0.852 |
| 0.35 | 0.583 | 0.019 | 0.111 | 0.852 |
| 0.40 | 0.417 | 0.037 | 0.130 | 0.815 |
| 0.45 | 0.333 | 0.056 | 0.111 | 0.815 |
| 0.50 | 0.167 | 0.093 | 0.130 | 0.759 |
| 0.55 | 0.167 | 0.130 | 0.130 | 0.722 |
| 0.60 | 0.083 | 0.167 | 0.130 | 0.685 |
| 0.65 | 0.000 | 0.389 | 0.074 | 0.519 |
| 0.70 | 0.000 | 0.667 | 0.037 | 0.287 |
| 0.75 | 0.000 | 0.759 | 0.037 | 0.204 |
| 0.80 | 0.000 | 0.907 | 0.000 | 0.093 |

Threshold sweep, cross-lingual questions, cosine gate only:

| min cosine | FPR | FNR | miss@5 | recall@5 |
|---|---|---|---|---|
| 0.30 | 0.750 | 0.000 | 0.167 | 0.833 |
| 0.35 | 0.583 | 0.000 | 0.167 | 0.833 |
| 0.40 | 0.417 | 0.000 | 0.167 | 0.833 |
| 0.45 | 0.333 | 0.000 | 0.167 | 0.833 |
| 0.50 | 0.167 | 0.000 | 0.167 | 0.833 |
| 0.55 | 0.167 | 0.167 | 0.167 | 0.667 |
| 0.60 | 0.083 | 0.500 | 0.000 | 0.500 |
| 0.65 | 0.000 | 0.500 | 0.000 | 0.500 |
| 0.70 | 0.000 | 0.667 | 0.000 | 0.333 |
| 0.75 | 0.000 | 1.000 | 0.000 | 0.000 |
| 0.80 | 0.000 | 1.000 | 0.000 | 0.000 |

## Why unanswerable queries get an answer

**baseline**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 6 | 6 | 0 | 19 | 0 |
| out_of_context_hard | 6 | 5 | 17 | 7 | 1 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.62 | 0.37 | Article 17. Right to erasure (‘right to be forgotten’) 1. Th |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.61 | 0.49 | Intermittent irrigation and maize yield Synthetic test docum |
| out_of_context_hard-07 | How do I install a wind turbine? | 0.46 | 0.70 |  Disconnect the solar array and wait five minutes before op |
| out_of_context-05 | Como se muda o pneu de um carro? | 0.39 | 0.79 | Noções de hemodinâmica De modo simplificado, a dinâmica do s |
| out_of_context_hard-03 | Qual é o tratamento da tuberculose? | 0.37 | 0.72 | Este método foi defendido por Aulo Cornélio Celso, Galeno e  |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.24 | 1.00 | Medición del pulso y de la presión arterial, en posición sen |
| out_of_context-03 | Como se faz um bolo de chocolate? | 0.21 | 0.71 |  Passo 1. Prenda a corda de segurança ao olhal de elevação  |
| out_of_context-11 | Quantos dias de férias tem um trabalhador por ano? | 0.20 | 0.84 | Regulamento (UE) 2016/679, artigos selecionados Excerto do R |
| out_of_context-01 | Quem ganhou o Campeonato do Mundo de futebol de 20 | 0.20 | 0.64 | No entanto, outros estudos mostram que a taxa varia de regiã |
| out_of_context-09 | What is the recipe for tomato soup? | 0.20 | 1.00 | 1. Introduction Maize is the main staple crop for millions o |
| out_of_context-07 | What is the best programming language for beginner | 0.09 | 1.00 | 1. Introduction Maize is the main staple crop for millions o |

**proposed**: the branch of the admission rule that let each chunk through (cosine, lexical coverage or both), and the answered queries with the highest cosine.

| category | queries | answered | chunks by cosine | chunks by coverage | chunks by both |
|---|---|---|---|---|---|
| out_of_context | 6 | 0 | 0 | 0 | 0 |
| out_of_context_hard | 6 | 3 | 17 | 2 | 0 |

| query | question | cosine | coverage | first chunk returned |
|---|---|---|---|---|
| out_of_context_hard-09 | What is the right to data portability? | 0.61 | 0.34 | Article 15. Right of access by the data subject 1. The data  |
| out_of_context_hard-05 | What fertiliser rate gave the highest maize yield? | 0.56 | 0.41 | Intermittent irrigation and maize yield in smallholder plots |
| out_of_context_hard-11 | ¿Cómo se trata la tuberculosis? | 0.24 | 0.61 | Medición del pulso y de la presión arterial, en posición sen |

## Latency and memory

Search without the question embedding (three SQL statements and Python), in ms:

| pipeline | p50 | p95 |
|---|---|---|
| baseline | 17 | 31 |
| proposed | 18 | 28 |

## Answerable queries that found no anchor in the first 5 chunks

**baseline**: 9 of 60

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.77 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-01 | en>en/pt | What does the GDPR mean by personal data? | 0.67 | top1: 8. The Commission shall be empowered to adopt delegated acts in accord |
| conceptual-03 | en>en/pt | Who is a processor under the regulation? | 0.64 | top1:  (b) as regards a processor with establishments in more than one Memb |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.53 | top1: Manual AquaSol SP-4000 Documento sintético de teste Página 2 1. Introd |
| cross_lingual-09 | pt>en | Qual é a altura manométrica máxima da bomba? | 0.49 | top1: 4.3 Cleaning the solar panels Clean the panels in the early morning wi |
| short_generic-03 | en>en | How to treat hypertension | 0.69 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-07 | pt>pt | O que é hipertensão? | 0.79 | top1: A hipertensão hipercaliémica familiar, conhecida por síndrome de Gordo |
| short_generic-09 | pt>pt | Tratamento da hipertensão | 0.70 | top1: Tratamento Alterações no estilo de vida A primeira forma do tratamento |
| short_generic-11 | es>es | ¿Qué es la hipertensión? | 0.78 | top1: Cerca de un tercio de la población adulta de los países desarrollados  |

**proposed**: 9 of 60

| query | pair | question | top cos | result |
|---|---|---|---|---|
| factual-11 | es>es | ¿Cuántos mililitros de etanol al día se aconsejan como máxim | 0.77 | top1: Reducir al mínimo el consumo de alcohol: al día no deben consumirse má |
| conceptual-03 | en>en/pt | Who is a processor under the regulation? | 0.63 | top1: • (b) as regards a processor with establishments in more than one Memb |
| conceptual-07 | en>en | What is alternate wetting and drying? | 0.56 | top1: Intermittent irrigation and maize yield in smallholder plots: a two-se |
| cross_lingual-03 | en>pt | How long is the warranty of the solar pump? | 0.57 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
| short_generic-03 | en>en | How to treat hypertension | 0.66 | top1: Stress reduction techniques such as biofeedback or transcendental medi |
| short_generic-09 | pt>pt | Tratamento da hipertensão | 0.68 | top1: A primeira forma do tratamento da hipertensão é idêntica às alterações |
| structural-11 | pt>pt | Que ação tomar perante o erro E-21 do controlador? | 0.50 | abstained |
| navigation-01 | en>en | On which page are the error codes of the pump explained? | 0.67 | top1: 4.3 Cleaning the solar panels . . . . . . . . . . . . . . . . . . . .  |
| navigation-05 | pt>pt | Em que página está o plano de manutenção? | 0.51 | top1: Bomba de Água Solar AquaSol SP-4000: Manual de Instalação e Manutenção |
