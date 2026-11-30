"""Write the benchmark queries as one JSONL file per category.

Run from `backend/`:   python -m tests.rag_eval.queries.build_queries

Each query is `(group, language, text, anchors)`:

* `group`: the set of documents that is searched (see `GROUPS`).
* `anchors`: verbatim spans that a correct answer must contain. One anchor is a tuple of
  alternatives, any of which covers it (for example the same fact in two languages). An empty
  list marks an unanswerable (out-of-context) query.

Ids are `<category>-NN`. The split alternates inside each category (`dev`, `test`, `dev`, ...), so
both halves hold every kind of query. A setting is tuned on `dev` and reported on `test`.
The spans are normalised by `metrics.normalise` before comparison, so case, accents,
punctuation and line breaks do not matter. `tests/test_rag_eval_dataset.py` checks that every
anchor occurs in its group's documents.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent

GROUPS = {
    "pt": ["manual_pt", "regulation_pt", "hypertension_pt"],
    "en": ["manual_en", "report_en", "study_en"],
    "legal": ["gdpr_en", "gdpr_pt"],
    "es": ["hypertension_es", "hypertension_en"],
}


def a(*alternatives: str) -> tuple[str, ...]:
    return tuple(alternatives)


# fmt: off
QUERIES: dict[str, list[tuple[str, str, str, list[tuple[str, ...]]]]] = {
    "factual": [
        ("en", "en", "What is the net income of the cooperative in 2023?", [a("net income of USD 4.82 million")]),
        ("en", "en", "How long is the warranty of the AquaSol pump?", [a("The warranty is 24 months from the date of purchase")]),
        ("en", "en", "What yield did deficit irrigation give?", [a("Deficit irrigation reduced the yield to 5.2 t/ha")]),
        ("en", "en", "What is the maximum head of the SP-4000 pump?", [a("Maximum head 80 m")]),
        ("pt", "pt", "Quanto custa a segunda via do bilhete de identidade?", [a("Segunda via do bilhete de identidade 250")]),
        ("pt", "pt", "Qual é a garantia da bomba AquaSol?", [a("A garantia é de 24 meses a partir da data de compra")]),
        ("pt", "pt", "Em que horário funciona o atendimento ao sábado?", [a("Sábado 08:00 às 12:00")]),
        ("pt", "pt", "Que percentagem dos casos de hipertensão são primários?", [a("cerca de 90–95% dos casos são primários")]),
        ("legal", "en", "Within how many hours must a personal data breach be notified to the supervisory authority?", [a("not later than 72 hours", "até 72 horas após ter tido conhecimento")]),
        ("legal", "pt", "Qual é o montante máximo das coimas mais elevadas do RGPD?", [a("up to 20 000 000 EUR", "coimas até 20 000 000 EUR")]),
        ("es", "es", "¿Cuántos mililitros de etanol al día se aconsejan como máximo a los varones?", [a("no más de 30 ml de etanol diarios en varones")]),
        ("es", "es", "¿Qué valores de presión definen la hipertensión de grado 2?", [a("140/90 mmHg para hipertensión grado 2")]),
    ],
    "conceptual": [
        ("legal", "en", "What does the GDPR mean by personal data?", [a("any information relating to an identified or identifiable natural person", "informação relativa a uma pessoa singular identificada ou identificável")]),
        ("legal", "pt", "O que é o consentimento do titular dos dados?", [a("any freely given, specific, informed and unambiguous indication", "uma manifestação de vontade livre, específica, informada e explícita")]),
        ("legal", "en", "Who is a processor under the regulation?", [a("processes personal data on behalf of the controller", "trate os dados pessoais por conta do responsável pelo tratamento")]),
        ("legal", "pt", "O que significa o princípio da minimização dos dados?", [a("limited to what is necessary in relation to the purposes", "limitados ao que é necessário relativamente às finalidades")]),
        ("en", "en", "How does the solar pump change its speed during the day?", [a("the pump runs faster and delivers more water")]),
        ("pt", "pt", "Como funciona a bomba solar quando o sol está fraco?", [a("Quando o sol está fraco a bomba trabalha mais devagar")]),
        ("en", "en", "What is alternate wetting and drying?", [a("soil water content fell to 50 percent of the available water")]),
        ("en", "en", "What does an unqualified audit opinion mean?", [a("present fairly the financial position of the cooperative")]),
        ("pt", "pt", "O que é a urgência hipertensiva?", [a("crise hipertensiva em que não se verifica lesão de órgãos-alvo")]),
        ("es", "es", "¿Por qué la apnea del sueño se relaciona con la hipertensión?", [a("la apnea del sueño es un trastorno común y una posible causa")]),
        ("es", "es", "¿Por qué el consumo de sal influye en la presión arterial?", [a("el consumo excesivo de sal induce y mantiene la hipertensión arterial")]),
        ("es", "en", "What is a hypertensive crisis?", [a("systolic pressure of 180 mmHg or a diastolic pressure of 120 mmHg")]),
    ],
    "procedural": [
        ("en", "en", "How do I lower the pump into the well?", [a("Lower the pump slowly")]),
        ("en", "en", "How do I replace the inlet filter?", [a("Unscrew the four screws of the filter cover")]),
        ("en", "en", "How do I clean the solar panels?", [a("Clean the panels in the early morning")]),
        ("en", "en", "What should I check when I start the pump for the first time?", [a("The green lamp lights when the voltage of the array")]),
        ("pt", "pt", "Como se substitui o filtro de entrada da bomba?", [a("Desaperte os quatro parafusos da tampa do filtro")]),
        ("pt", "pt", "Que fotografias preciso para pedir a segunda via do bilhete de identidade?", [a("Duas fotografias tipo passe, a cores e com fundo branco")]),
        ("pt", "pt", "Como posso apresentar uma reclamação?", [a("Preenchendo o livro de reclamações disponível no balcão")]),
        ("pt", "pt", "Como limpar os painéis solares?", [a("Limpe os painéis de manhã cedo")]),
        ("legal", "en", "How quickly must a controller answer a data subject's request?", [a("within one month of receipt of the request", "no prazo de um mês a contar da data de receção do pedido")]),
        ("legal", "pt", "Como se retira o consentimento?", [a("as easy to withdraw as to give consent", "tão fácil de retirar quanto de dar")]),
        ("es", "en", "How should a person be seated when blood pressure is measured with a cuff?", [a("seated with their back supported, feet flat on the floor")]),
        ("es", "es", "¿Cómo se debe colocar el manguito para medir la presión arterial?", [a("no debe haber ropa entre la piel y el manguito")]),
    ],
    "misspelled": [
        ("en", "en", "Waht is the net incom of the cooperatve in 2023?", [a("net income of USD 4.82 million")]),
        ("en", "en", "How long is the warrenty of the AquaSol pomp?", [a("The warranty is 24 months from the date of purchase")]),
        ("en", "en", "How do I replce the inlet filtre?", [a("Unscrew the four screws of the filter cover")]),
        ("en", "en", "Wich irigation regime saved the most watter?", [a("used 28 percent less water")]),
        ("en", "en", "What was the capitl adequacy ration at the end of 2023?", [a("The capital adequacy ratio was 18.6 percent at the end of 2023")]),
        ("legal", "en", "Whithin how many hours must a data breech be notifed?", [a("not later than 72 hours", "até 72 horas após ter tido conhecimento")]),
        ("pt", "pt", "Quanto custa a segunta via do bilhete de identidae?", [a("Segunda via do bilhete de identidade 250")]),
        ("pt", "pt", "Qual é o horario de atendimeno ao sabado?", [a("Sábado 08:00 às 12:00")]),
        ("pt", "pt", "Cmo troco o filtro de entrda da bomba?", [a("Desaperte os quatro parafusos da tampa do filtro")]),
        ("pt", "pt", "Qual e a garntia da bonba AquaSol?", [a("A garantia é de 24 meses a partir da data de compra")]),
        ("pt", "pt", "Que percentagem dos casos de hipertençao sao primarios?", [a("cerca de 90–95% dos casos são primários")]),
        ("pt", "pt", "Como reclamr no atendimento ao cidadao?", [a("Preenchendo o livro de reclamações")]),
    ],
    "acronym_identifier": [
        ("en", "en", "What does error E-17 mean?", [a("E-17 Array voltage too low")]),
        ("en", "en", "When must the filter FLT-220 be replaced?", [a("FLT-220 when the flow falls by more than 20 percent")]),
        ("en", "en", "What is the CB-30 cable for?", [a("order the extension cable CB-30")]),
        ("en", "en", "What does IP68 mean for this pump?", [a("Protection class of the pump IP68")]),
        ("en", "en", "Which standard is used to test the pump, ISO 9906?", [a("Pump test standard ISO 9906")]),
        ("pt", "pt", "Qual é o significado do erro E-40?", [a("E-40 Interruptor de bóia aberto")]),
        ("pt", "pt", "Para que serve o cabo CB-30?", [a("encomende o cabo de extensão CB-30")]),
        ("pt", "pt", "Qual é a taxa do artigo 6 para a certidão de casamento?", [a("Certidão de casamento 150 10 dias úteis")]),
        ("legal", "en", "What does Article 17 of the GDPR say about erasure?", [a("the erasure of personal data concerning him or her without undue delay", "o apagamento dos seus dados pessoais sem demora injustificada")]),
        ("legal", "pt", "O que determina o artigo 83.º sobre as coimas até 10 000 000 EUR?", [a("fines up to 10 000 000 EUR", "coimas até 10 000 000 EUR")]),
        ("en", "en", "What are T1, T2 and T3 in the irrigation trial?", [a("T1, continuous irrigation"), a("T2, alternate wetting and drying"), a("T3, deficit irrigation")]),
        ("pt", "pt", "O que é a norma ISO 9906?", [a("Norma de ensaio da bomba ISO 9906")]),
    ],
    "cross_lingual": [
        ("pt", "en", "How much does a second copy of the identity card cost?", [a("Segunda via do bilhete de identidade 250")]),
        ("pt", "en", "What photographs are needed to get a replacement ID card?", [a("Duas fotografias tipo passe, a cores e com fundo branco")]),
        ("pt", "en", "How long is the warranty of the solar pump?", [a("A garantia é de 24 meses a partir da data de compra")]),
        ("pt", "en", "What does error E-17 mean on the controller?", [a("E-17 Tensão do painel demasiado baixa")]),
        ("pt", "en", "What percentage of hypertension cases are primary?", [a("cerca de 90–95% dos casos são primários")]),
        ("pt", "en", "How many working days does the service have to answer a complaint?", [a("responde a cada reclamação no prazo máximo de 10 dias úteis")]),
        ("en", "pt", "Qual foi o resultado líquido da cooperativa em 2023?", [a("net income of USD 4.82 million")]),
        ("en", "pt", "Quanta água poupou a rega alternada em relação à rega contínua?", [a("used 28 percent less water")]),
        ("en", "pt", "Qual é a altura manométrica máxima da bomba?", [a("Maximum head 80 m")]),
        ("en", "pt", "Quantos minutos de funcionamento a seco danificam o impulsor?", [a("Dry running for more than 10 minutes damages the impeller")]),
        ("en", "pt", "Qual era o rácio de adequação de capital no fim de 2023?", [a("The capital adequacy ratio was 18.6 percent at the end of 2023")]),
        ("en", "pt", "Quantos membros tinha a cooperativa no fim de 2023?", [a("from 41,200 to 46,850 members")]),
    ],
    "out_of_context": [
        ("pt", "pt", "Quem ganhou o Campeonato do Mundo de futebol de 2018?", []),
        ("pt", "pt", "Qual é a capital da Austrália?", []),
        ("pt", "pt", "Como se faz um bolo de chocolate?", []),
        ("pt", "pt", "Qual é a cotação do bitcoin hoje?", []),
        ("pt", "pt", "Como se muda o pneu de um carro?", []),
        ("en", "en", "Who painted the Mona Lisa?", []),
        ("en", "en", "What is the best programming language for beginners?", []),
        ("en", "en", "How tall is Mount Everest?", []),
        ("en", "en", "What is the recipe for tomato soup?", []),
        ("legal", "en", "What is the prison sentence for theft?", []),
        ("legal", "pt", "Quantos dias de férias tem um trabalhador por ano?", []),
        ("es", "es", "¿Cuál es la capital de Francia?", []),
    ],
    "out_of_context_hard": [
        ("pt", "pt", "Como se renova a carta de condução?", []),
        ("pt", "pt", "Quanto custa um passaporte?", []),
        ("pt", "pt", "Qual é o tratamento da tuberculose?", []),
        ("pt", "pt", "Como se instala uma turbina eólica?", []),
        ("en", "en", "What fertiliser rate gave the highest maize yield?", []),
        ("en", "en", "What is the exchange rate risk of the cooperative?", []),
        ("en", "en", "How do I install a wind turbine?", []),
        ("en", "en", "How do I open a bank account at the cooperative?", []),
        ("legal", "en", "What is the right to data portability?", []),
        ("legal", "en", "What is the minimum age for a child to give consent?", []),
        ("es", "es", "¿Cómo se trata la tuberculosis?", []),
        ("es", "en", "What is the treatment for influenza?", []),
    ],
    "short_generic": [
        ("es", "en", "What is hypertension?", [a("also known as high blood pressure is a long term medical condition")]),
        ("es", "en", "Hypertension symptoms", [a("hypertension is rarely accompanied by symptoms")]),
        ("es", "en", "How to treat hypertension", [a("lifestyle changes include weight loss, physical exercise, decreased salt intake")]),
        ("es", "en", "hypertension medication", [a("medications for hypertension include thiazide diuretics")]),
        ("es", "en", "high blood pressure in pregnancy", [a("are diagnostic of hypertension in pregnancy")]),
        ("es", "en", "hypertension stages", [a("at or above 130/80 (stage 1) or 140/90 (stage 2) mmHg")]),
        ("pt", "pt", "O que é hipertensão?", [a("hipertensão arterial é uma doença crónica em que a pressão sanguínea nas artérias")]),
        ("pt", "pt", "Sintomas de hipertensão", [a("A hipertensão raramente é acompanhada de outros sinais ou sintomas")]),
        ("pt", "pt", "Tratamento da hipertensão", [a("as alterações no estilo de vida e a medicação permitem diminuir a pressão arterial")]),
        ("pt", "pt", "Hipertensão na gravidez", [a("a hipertensão manifesta-se em cerca de 8 a 10% dos casos de gravidez")]),
        ("es", "es", "¿Qué es la hipertensión?", [a("la hipertensión arterial (HTA) es una enfermedad crónica")]),
        ("es", "es", "síntomas de la hipertensión", [a("no resultaría extraño que no se recolecten muchos síntomas")]),
    ],
    "multi_chunk": [
        ("en", "en", "What is the weight of the pump unit and how often must the inlet filter be replaced?", [a("Weight of the pump unit 14 kg"), a("Replace the inlet filter FLT-220 Every 12 months")]),
        ("en", "en", "What are the net income and the capital adequacy ratio of the cooperative in 2023?", [a("net income of USD 4.82 million"), a("The capital adequacy ratio was 18.6 percent at the end of 2023")]),
        ("en", "en", "Which irrigation treatment used the least water and which one gave the highest yield?", [a("used 28 percent less water"), a("Continuous irrigation gave the highest yield")]),
        ("en", "en", "How is the pump lowered into the well and what does error E-40 mean?", [a("Lower the pump slowly"), a("E-40 Float switch open")]),
        ("pt", "pt", "Qual é a taxa e o prazo da segunda via do bilhete de identidade e que fotografias são precisas?", [a("Segunda via do bilhete de identidade 250 15 dias úteis"), a("Duas fotografias tipo passe")]),
        ("pt", "pt", "Qual é o horário ao sábado e até que horas se distribuem senhas?", [a("Sábado 08:00 às 12:00"), a("As senhas são distribuídas até 30 minutos antes do encerramento")]),
        ("pt", "pt", "Quem está isento de taxas e como se faz uma reclamação?", [a("com mais de 65 anos"), a("Preenchendo o livro de reclamações")]),
        ("pt", "pt", "Quais são as causas da hipertensão primária e o que é uma crise hipertensiva?", [a("excesso de sal na dieta, excesso de peso"), a("diastólica superior a 120 mmHg")]),
        ("legal", "en", "What must a data breach notification contain and within what time must it be sent?", [a("describe the nature of the personal data breach", "descrever a natureza da violação dos dados pessoais"), a("not later than 72 hours", "até 72 horas após ter tido conhecimento")]),
        ("legal", "pt", "Quais são os montantes das duas escalas de coimas?", [a("fines up to 10 000 000 EUR", "coimas até 10 000 000 EUR"), a("fines up to 20 000 000 EUR", "coimas até 20 000 000 EUR")]),
        ("es", "en", "How is hypertension defined by blood pressure and which lifestyle changes treat it?", [a("at or above 130/80 (stage 1) or 140/90 (stage 2) mmHg"), a("decreased salt intake, reducing alcohol intake, and a healthy diet")]),
        ("es", "es", "¿Qué presión define la hipertensión de grado 2 y cómo se relaciona con la apnea del sueño?", [a("140/90 mmHg para hipertensión grado 2"), a("la apnea del sueño es un trastorno común")]),
    ],
    "structural": [
        ("en", "en", "What is the rated power of the pump?", [a("Rated power 1,200 W")]),
        ("en", "en", "What is the input voltage range from the solar array?", [a("Input voltage from the solar array 60 to 150 V DC")]),
        ("en", "en", "How much did the cooperative lend to livestock?", [a("Livestock 18.3 19%")]),
        ("en", "en", "What was the return on equity in 2023 and in 2022?", [a("Return on equity 11.8% 11.2%")]),
        ("en", "en", "What is the water productivity of treatment T2?", [a("T2 alternate wetting and drying 6.1 460 1.33")]),
        ("en", "en", "Which maintenance task is done every month and by whom?", [a("Clean the solar panels Every month Operator")]),
        ("en", "en", "What are the terms of the equipment loan?", [a("Equipment loan: up to USD 20,000, repaid in 36 months")]),
        ("pt", "pt", "Qual é o caudal máximo da bomba?", [a("Caudal máximo 4,5 m3/h")]),
        ("pt", "pt", "Qual é o prazo de entrega da certidão de casamento?", [a("Certidão de casamento 150 10 dias úteis")]),
        ("pt", "pt", "Quem verifica o desgaste do impulsor e de quanto em quanto tempo?", [a("Verificar o desgaste do impulsor De 24 em 24 meses Técnico")]),
        ("pt", "pt", "Que ação tomar perante o erro E-21 do controlador?", [a("E-21 Sobrecorrente do motor Desligue")]),
        ("pt", "pt", "Quem tem atendimento prioritário?", [a("as pessoas idosas, as mulheres grávidas e as pessoas com deficiência têm atendimento prioritário")]),
    ],
    "navigation": [
        ("en", "en", "On which page are the error codes of the pump explained?", [a("5.1 Error codes 4")]),
        ("en", "en", "Where can I find the section about cleaning the solar panels?", [a("4.3 Cleaning the solar panels 3")]),
        ("en", "en", "On which page of the report is the independent audit?", [a("5.2 Independent audit 3")]),
        ("en", "en", "Which page of the report covers credit risk?", [a("3.3 Credit risk 3")]),
        ("pt", "pt", "Em que página está o plano de manutenção?", [a("4.1 Plano de manutenção 3")]),
        ("pt", "pt", "Em que página se explica o primeiro arranque?", [a("3.3 Primeiro arranque 3")]),
        ("pt", "pt", "Em que página está o artigo sobre como reclamar?", [a("Artigo 8. Como reclamar 3")]),
        ("pt", "pt", "Em que página está a isenção de taxas?", [a("Artigo 7. Isenção de taxas 3")]),
        ("legal", "en", "On which page of the excerpt is the article on breach notification?", [a("Notification of a personal data breach to the supervisory authority 8", "Notificação de uma violação de dados pessoais à autoridade de controlo 9")]),
        ("en", "en", "Who wrote the paper about pumping capacity and irrigated area?", [a("Mabunda, T., Lima, R. and Chen, Y. (2019)")]),
        ("en", "en", "What is the DOI of the review of alternate wetting and drying in rice?", [a("doi:10.5555/rsl.2016.081")]),
        ("en", "en", "In which journal was the study on irrigation of maize on heavy clay soils published?", [a("Irrigation of maize on heavy clay soils. Agricultural Water Review")]),
    ],
}
# fmt: on


def main() -> None:
    for category, queries in QUERIES.items():
        lines = []
        for number, (group, language, text, anchors) in enumerate(queries, start=1):
            lines.append(
                json.dumps(
                    {
                        "id": f"{category}-{number:02d}",
                        "group": group,
                        "language": language,
                        "category": category,
                        "text": text,
                        "answerable": bool(anchors),
                        "anchors": [list(anchor) for anchor in anchors],
                        "split": "dev" if number % 2 else "test",
                    },
                    ensure_ascii=False,
                )
            )
        (HERE / f"{category}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{category}: {len(lines)} queries")
    (HERE / "groups.json").write_text(json.dumps(GROUPS, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
