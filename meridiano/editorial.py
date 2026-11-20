"""Contenido editorial de Meridiano: briefings, calendario, guías y pantallas.

Son textos educativos y eventos simulados. No son noticias reales ni una agenda
económica oficial. El objetivo es aprender a leer el contexto.
"""

from __future__ import annotations

from datetime import date, timedelta


TODAY = date.today()


def _d(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


NEWS: list[dict] = [
    {
        "id": "tipos-y-bonos",
        "title": "Qué mira el mercado cuando sube un tipo de interés",
        "summary": "Los tipos no mueven solo los bonos. Cambian el coste de la deuda, la valoración de las acciones y el atractivo de la caja.",
        "category": "Macro",
        "date": _d(-1),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["US10Y", "SPX", "EURUSD"],
        "why": "Porque una subida de tipos cambia la tasa a la que se descuentan todos los beneficios futuros.",
        "watch": "La diferencia entre lo que esperaba el mercado y lo que ocurre. El nivel importa menos que la sorpresa.",
        "body": [
            "Cuando el banco central sube los tipos, el precio del dinero aumenta. Para una empresa endeudada, eso significa más intereses y menos beneficio. Para un bono que ya existe, significa que su cupón fijo vale menos en comparación con los nuevos bonos. Para una acción de crecimiento, significa que los beneficios futuros valen menos hoy.",
            "La relación no es automática. Si los tipos suben porque la economía va bien, las acciones pueden subir. Si suben porque la inflación se descontrola, suelen caer. El mercado no reacciona al nivel de tipos, sino a la diferencia entre lo esperado y lo que finalmente ocurre.",
            "Lo más útil es mirar los tipos reales: el tipo nominal menos la inflación. Son los que de verdad importan para valorar activos. Un tipo nominal del 5 % con una inflación del 5 % es un tipo real del 0 %, mucho más expansivo de lo que parece.",
            "Para tu cartera, revisa la duración de tus bonos, la deuda de tus empresas y la exposición a divisas. No hace falta predecir el siguiente movimiento del banco central; basta con saber qué parte de tu cartera es sensible a él.",
        ],
    },
    {
        "id": "leer-resultados",
        "title": "Cómo leer un informe de resultados en cinco minutos",
        "summary": "Ventas, margen, caja y guidance. El orden importa más que la cantidad de datos.",
        "category": "Fundamentos",
        "date": _d(-2),
        "read_time": 5,
        "sentiment": "neutral",
        "tickers": ["AAPL", "MSFT", "NVDA"],
        "why": "Porque el precio se mueve por lo que cambia respecto a lo que el mercado ya descontaba.",
        "watch": "Crecimiento de ingresos, margen bruto, flujo de caja libre y guidance. Y compara con el trimestre anterior.",
        "body": [
            "Un informe de resultados no se lee de arriba abajo como una novela. Empieza por las ventas: ¿crecen, se estancan o caen? Después mira el margen bruto: ¿la empresa mantiene poder de fijación de precios o está comprando crecimiento con descuentos?",
            "El siguiente paso es el beneficio operativo. Ahí se ve si el crecimiento se está traduciendo en eficiencia o si se lo comen los gastos. No te quedes con el beneficio neto: puede estar distorsionado por impuestos, ventas de activos o partidas extraordinarias.",
            "La caja es la prueba de fuego. Compara el flujo de caja operativo con el beneficio neto. Si el beneficio sube pero la caja baja, pregunta por qué. El flujo de caja libre, después de inversiones, es lo que queda para dividendos, recompras o deuda.",
            "Por último, el guidance. El mercado ya esperaba algo. Lo que mueve la acción es la diferencia entre la guía y las expectativas, no el resultado pasado. Una empresa puede batir récord y caer un 8 % si su previsión decepciona.",
        ],
    },
    {
        "id": "per-trampas",
        "title": "PER bajo no siempre significa barato: tres trampas",
        "summary": "Beneficios cíclicos, deuda y contabilidad pueden hacer que un PER de 8× sea mucho más caro que uno de 25×.",
        "category": "Valoración",
        "date": _d(-3),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["XOM", "REP.MC", "JPM"],
        "why": "Porque el PER usa el beneficio del pasado, y el mercado compra el beneficio del futuro.",
        "watch": "La sostenibilidad del beneficio, el ciclo del sector y la deuda. Un PER bajo con beneficio en máximos históricos puede ser una trampa.",
        "body": [
            "La primera trampa es el ciclo. Una empresa petrolera puede cotizar a 8× porque el precio del crudo está en máximos y el beneficio es excepcional. Si el crudo cae, el beneficio se desploma y el PER se dispara. Lo que parecía barato era un beneficio de pico.",
            "La segunda es la deuda. El PER no incluye el balance. Dos empresas con el mismo beneficio y el mismo precio pueden tener riesgos muy distintos si una debe 5 veces su EBITDA y la otra tiene caja neta. El EV/EBITDA o la deuda neta/EBITDA completan la foto.",
            "La tercera es la contabilidad. Beneficios inflados por capitalizaciones agresivas, cambios de criterio o ventas de activos pueden hacer que el PER parezca atractivo. Compara el beneficio con el flujo de caja libre y revisa las partidas extraordinarias.",
            "El PER sigue siendo útil, pero como punto de partida. Úsalo junto con crecimiento, calidad, deuda y valoración absoluta. Un múltiplo bajo sin calidad es una máquina de value traps.",
        ],
    },
    {
        "id": "dividendos-sostenibles",
        "title": "Dividendos: yield alto vs dividendo sostenible",
        "summary": "Un 8 % de rentabilidad por dividendo puede ser una señal de alarma. Mira el payout y el flujo de caja libre.",
        "category": "Dividendos",
        "date": _d(-4),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["TEF.MC", "IBE.MC", "JNJ"],
        "why": "Porque el mercado suele descontar en el precio la probabilidad de que el dividendo se recorte.",
        "watch": "Payout, FCF, deuda y historial de recortes. Un yield alto con payout del 100 % no es rentable: es frágil.",
        "body": [
            "La rentabilidad por dividendo es una foto: dividendo anual dividido entre el precio. Si el precio cae mucho, el yield sube. Eso no significa que la empresa sea mejor; a veces significa que el mercado espera un recorte.",
            "El payout ratio te dice qué parte del beneficio se reparte. Un payout del 40 % deja margen; uno del 90 % deja poco. Pero el beneficio contable no siempre es caja: compara el dividendo con el flujo de caja libre.",
            "La deuda también importa. Una empresa puede pagar el dividendo con deuda durante un tiempo, pero no para siempre. Si el payout es alto, la deuda crece y el FCF no cubre el dividendo, el riesgo de recorte aumenta.",
            "Un dividendo sostenible no es el que más paga, sino el que puede seguir pagando y creciendo. A largo plazo, el crecimiento del dividendo y la reinversión suelen pesar más que el yield inicial.",
        ],
    },
    {
        "id": "diversificar",
        "title": "Por qué tu cartera necesita activos que no se muevan juntos",
        "summary": "La diversificación no es tener muchas cosas: es tener cosas con correlaciones bajas.",
        "category": "Cartera",
        "date": _d(-5),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["VWCE", "EUNA", "4GLD"],
        "why": "Porque el riesgo de una cartera no es la media de sus riesgos, sino cómo se combinan.",
        "watch": "Correlaciones, pesos y horizonte. En una crisis, muchas correlaciones suben y la diversificación se reduce.",
        "body": [
            "Si tienes 20 acciones tecnológicas, no estás diversificado: estás concentrado en un sector. La diversificación real viene de combinar activos que responden a factores distintos: empresas globales, bonos, oro, efectivo, inmobiliario.",
            "La correlación mide si dos activos se mueven juntos. Va de -1 a +1. Cuanto más baja, más reduce el riesgo de la cartera. El problema es que las correlaciones cambian y suelen aumentar en las crisis, justo cuando más necesitas que no se muevan juntos.",
            "Por eso conviene mirar el conjunto, no cada pieza por separado. Una cartera 75 % renta variable y 25 % bonos puede tener menos riesgo que una cartera 100 % de acciones, aunque los bonos por sí solos no sean emocionantes.",
            "No existe la cartera perfecta. Existe la cartera que puedes mantener durante una caída. Si la volatilidad te va a hacer vender, baja el riesgo antes de que llegue la crisis.",
        ],
    },
    {
        "id": "etf-acumulacion",
        "title": "ETFs: acumulación vs distribución y el detalle fiscal",
        "summary": "Elegir bien la clase del ETF puede ahorrarte impuestos y comisiones durante años.",
        "category": "ETFs",
        "date": _d(-6),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["VWCE", "IWDA", "SPY"],
        "why": "Porque la diferencia entre acumular y distribuir no es solo comodidad: cambia cuándo tributas.",
        "watch": "Domicilio, UCITS, TER, índice y política de reparto. En España, los ETFs no tienen traspaso exento.",
        "body": [
            "Un ETF de acumulación reinvierte los dividendos dentro del fondo. No recibes efectivo, pero el valor de tu participación crece. Un ETF de distribución te paga los dividendos y tú decides qué hacer con ellos.",
            "En España, los dividendos tributan en la base del ahorro. Con un ETF de acumulación, difieres la tributación hasta que vendas, lo que puede mejorar el interés compuesto. Con uno de distribución, tributas cada año por los dividendos recibidos.",
            "La fiscalidad no es lo único. Los ETFs de acumulación suelen ser más eficientes para carteras de largo plazo; los de distribución pueden tener sentido si necesitas rentas o si tu país los trata mejor.",
            "Antes de comprar, revisa el domicilio del fondo, el TER, el índice, la divisa y el KID. Un ETF UCITS no es automáticamente mejor para todos; depende de tu residencia y de tu horizonte.",
        ],
    },
    {
        "id": "vix-miedo",
        "title": "El VIX no predice el futuro: mide el precio del miedo",
        "summary": "Un VIX alto indica nerviosismo, no una dirección. Puede quedarse alto mientras el mercado sube.",
        "category": "Riesgo",
        "date": _d(-7),
        "read_time": 3,
        "sentiment": "neutral",
        "tickers": ["SPX", "VIX"],
        "why": "Porque muchos inversores confunden volatilidad con dirección.",
        "watch": "El nivel, la tendencia y la diferencia con la volatilidad realizada. Un VIX bajo no significa que no haya riesgo.",
        "body": [
            "El VIX mide la volatilidad implícita de las opciones del S&P 500 a 30 días. Es lo que el mercado paga por protegerse. Cuando hay miedo, las opciones de venta se encarecen y el VIX sube.",
            "Pero el VIX no dice si el mercado va a subir o bajar. Un VIX alto puede acompañar una caída, una recuperación o un mercado lateral. Es una medida de incertidumbre, no de dirección.",
            "Tampoco es una garantía de suelo. En 2008 y 2020, el VIX se mantuvo alto durante semanas mientras el mercado seguía cayendo. Los suelos se confirman después, no en directo.",
            "Úsalo como contexto: si el VIX está en 35, el mercado está nervioso y los movimientos serán más grandes. Ajusta el tamaño de tus posiciones, no tu pronóstico.",
        ],
    },
    {
        "id": "fcf-manda",
        "title": "Qué es el flujo de caja libre y por qué manda",
        "summary": "El beneficio contable se puede maquillar. La caja, mucho menos.",
        "category": "Fundamentos",
        "date": _d(-8),
        "read_time": 4,
        "sentiment": "neutral",
        "tickers": ["MSFT", "AMZN", "ITX.MC"],
        "why": "Porque una empresa puede ser rentable en papel y quedarse sin caja para pagar sus deudas.",
        "watch": "FCF positivo y creciente, conversión de beneficio en caja y capex. Un FCF negativo no siempre es malo si es por inversión de crecimiento.",
        "body": [
            "El flujo de caja libre es la caja que queda después de pagar las inversiones necesarias para mantener y hacer crecer el negocio. Es el dinero disponible para dividendos, recompras, deuda o nuevas inversiones.",
            "Se calcula a partir del flujo de caja operativo menos el capex. Si una empresa gana 100 millones pero necesita invertir 120 para mantener la planta, su FCF es negativo. Eso no siempre es malo: puede estar construyendo el futuro. Pero hay que entender por qué.",
            "Compara el FCF con el beneficio neto. Si el beneficio sube y el FCF baja durante varios años, algo no cuadra: quizá se están capitalizando gastos, o el capital circulante se está comiendo la caja.",
            "Para el inversor, el FCF es la materia prima de la valoración. Un DCF, un dividendo o una recompra solo son sostenibles si hay caja detrás. El beneficio es una opinión; la caja es un hecho.",
        ],
    },
]


CALENDAR: list[dict] = [
    {
        "date": _d(-2), "time": "14:30", "country": "EE. UU.", "code": "US",
        "event": "Inflación CPI (interanual)", "importance": 3,
        "actual": "3,1 %", "forecast": "3,0 %", "previous": "3,2 %", "unit": "%",
        "explain": "La inflación mide la subida de precios. Si sorprende al alza, el mercado suele descontar tipos más altos durante más tiempo.",
        "affects": ["US10Y", "SPX", "EURUSD"],
    },
    {
        "date": _d(-1), "time": "11:00", "country": "Zona euro", "code": "EU",
        "event": "Decisión de tipos del BCE", "importance": 3,
        "actual": "2,50 %", "forecast": "2,50 %", "previous": "2,75 %", "unit": "%",
        "explain": "El BCE fija el precio del dinero en la eurozona. La rueda de prensa puede mover más que la decisión.",
        "affects": ["SX5E", "DE10Y", "EURUSD"],
    },
    {
        "date": _d(0), "time": "15:30", "country": "EE. UU.", "code": "US",
        "event": "Solicitudes de desempleo", "importance": 2,
        "actual": "221 K", "forecast": "225 K", "previous": "218 K", "unit": "K",
        "explain": "Mide el número de personas que piden prestación por desempleo. Un dato bajo indica un mercado laboral fuerte.",
        "affects": ["SPX", "US2Y", "DXY"],
    },
    {
        "date": _d(0), "time": "16:00", "country": "EE. UU.", "code": "US",
        "event": "Confianza del consumidor (Michigan)", "importance": 2,
        "actual": None, "forecast": "71,5", "previous": "70,8", "unit": "índice",
        "explain": "Mide cómo perciben los consumidores la economía. El consumo es una gran parte del PIB estadounidense.",
        "affects": ["SPX", "AMZN", "COST"],
    },
    {
        "date": _d(1), "time": "09:00", "country": "Zona euro", "code": "EU",
        "event": "PMI compuesto (preliminar)", "importance": 2,
        "actual": None, "forecast": "51,2", "previous": "50,8", "unit": "índice",
        "explain": "Por encima de 50 indica expansión. Es un indicador adelantado de la actividad económica.",
        "affects": ["SX5E", "DAX", "EURUSD"],
    },
    {
        "date": _d(1), "time": "14:30", "country": "EE. UU.", "code": "US",
        "event": "Nóminas no agrícolas (NFP)", "importance": 3,
        "actual": None, "forecast": "180 K", "previous": "165 K", "unit": "K",
        "explain": "El dato de empleo más seguido de EE. UU. Un mercado laboral fuerte puede retrasar los recortes de tipos.",
        "affects": ["SPX", "US10Y", "DXY"],
    },
    {
        "date": _d(2), "time": "11:00", "country": "Alemania", "code": "DE",
        "event": "Producción industrial (mensual)", "importance": 1,
        "actual": None, "forecast": "0,3 %", "previous": "-0,2 %", "unit": "%",
        "explain": "Mide la producción de fábricas y minas. Es importante para el ciclo industrial europeo.",
        "affects": ["DAX", "SAP", "AIR.PA"],
    },
    {
        "date": _d(3), "time": "14:30", "country": "EE. UU.", "code": "US",
        "event": "Precios al productor (IPP, interanual)", "importance": 2,
        "actual": None, "forecast": "2,7 %", "previous": "2,6 %", "unit": "%",
        "explain": "Mide la inflación en la puerta de la fábrica. Anticipa presiones que pueden acabar llegando al consumidor.",
        "affects": ["SPX", "US10Y", "DXY"],
    },
    {
        "date": _d(4), "time": "14:00", "country": "EE. UU.", "code": "US",
        "event": "Decisión de tipos de la Fed", "importance": 3,
        "actual": None, "forecast": "4,50 %", "previous": "4,75 %", "unit": "%",
        "explain": "La Fed decide el tipo de interés de referencia. El comunicado y las proyecciones importan tanto como la decisión.",
        "affects": ["SPX", "US10Y", "GOLD"],
    },
    {
        "date": _d(5), "time": "11:00", "country": "España", "code": "ES",
        "event": "Inflación armonizada (interanual)", "importance": 2,
        "actual": None, "forecast": "2,4 %", "previous": "2,6 %", "unit": "%",
        "explain": "La inflación española condiciona la política del BCE y el poder de compra de los hogares.",
        "affects": ["ES10Y", "IBE.MC", "SAN.MC"],
    },
    {
        "date": _d(6), "time": "15:30", "country": "EE. UU.", "code": "US",
        "event": "PIB trimestral (anualizado)", "importance": 2,
        "actual": None, "forecast": "2,2 %", "previous": "2,0 %", "unit": "%",
        "explain": "Mide el crecimiento de la economía. Un dato fuerte puede ser positivo para beneficios y negativo para bonos.",
        "affects": ["SPX", "US10Y", "DXY"],
    },
    {
        "date": _d(7), "time": "10:00", "country": "Zona euro", "code": "EU",
        "event": "Ventas minoristas (mensual)", "importance": 1,
        "actual": None, "forecast": "0,4 %", "previous": "0,1 %", "unit": "%",
        "explain": "Mide el gasto de los hogares. Es una señal del consumo, motor principal del PIB europeo.",
        "affects": ["SX5E", "ITX.MC", "EURUSD"],
    },
]


GUIDES: list[dict] = [
    {
        "slug": "analizar-accion",
        "title": "Cómo analizar una acción en 10 minutos",
        "subtitle": "Un recorrido ordenado por negocio, números, valoración y riesgo. Sin saltarte la parte incómoda.",
        "category": "Fundamentos",
        "read_time": 10,
        "intro": "No necesitas un máster para entender una empresa. Necesitas un orden. Esta guía usa una ficha real de Meridiano como ejemplo y te dice qué mirar, en qué orden y qué preguntas hacerte.",
        "sections": [
            {"heading": "1. Entiende el negocio antes que el múltiplo", "body": "Escribe en una frase cómo gana dinero la empresa. Si no puedes, no la compras. Después identifica a sus clientes, a sus competidores y qué le impide subir precios. Un PER bajo en un negocio que se está quedando sin mercado no es una oportunidad."},
            {"heading": "2. Mira el crecimiento y los márgenes", "body": "¿Los ingresos crecen? ¿Los márgenes se mantienen o se comprimen? Una empresa puede crecer mucho y destruir valor si cada venta nueva cuesta más de lo que aporta. Compara los últimos tres años, no solo el último trimestre."},
            {"heading": "3. Comprueba la caja y la deuda", "body": "El beneficio es una opinión; la caja es un hecho. Compara el flujo de caja libre con el beneficio neto. Revisa la deuda neta/EBITDA y los vencimientos. Una empresa con buena caja puede superar una crisis; una endeudada, no siempre."},
            {"heading": "4. Valora con más de un método", "body": "Usa PER, EV/EBITDA y un DCF sencillo. Si los tres dicen cosas muy distintas, entiende por qué. El valor razonable no es un número exacto: es un rango. Exige un margen de seguridad si el negocio es incierto."},
            {"heading": "5. Escribe la tesis y el riesgo", "body": "Antes de comprar, escribe por qué la compras, qué tiene que pasar para que funcione y qué te haría vender. Si no puedes escribir el riesgo principal en una frase, no tienes una tesis: tienes una esperanza."},
        ],
    },
    {
        "slug": "cartera-aguanta",
        "title": "Cómo construir una cartera que aguante",
        "subtitle": "Diversificación, riesgo y rebalanceo para un inversor que no quiere mirar el mercado todos los días.",
        "category": "Cartera",
        "read_time": 12,
        "intro": "Una cartera no se construye para ganar en el mejor año. Se construye para llegar al final sin vender en el peor. Estas son las decisiones que de verdad importan.",
        "sections": [
            {"heading": "1. Define el horizonte y el dinero que no necesitas", "body": "El horizonte manda. Si necesitas el dinero en menos de cinco años, la renta variable no debería ser el núcleo. Antes de invertir, ten un colchón de emergencia y elimina las deudas caras."},
            {"heading": "2. Elige el riesgo antes que los productos", "body": "Decide qué caída máxima puedes tolerar sin vender. Una cartera 100 % bolsa puede caer un 50 %. Una 60/40, alrededor del 25-30 %. Si no sabes cómo reaccionarías, empieza con menos riesgo del que crees que aguantas."},
            {"heading": "3. Diversifica por factores, no por número de tickers", "body": "Combina regiones, sectores y clases de activos. Un ETF global ya diversifica por empresa y país. Añade renta fija y, si quieres, oro o efectivo. No añadas 15 ETFs temáticos que se solapan."},
            {"heading": "4. Controla costes e impuestos", "body": "Un TER alto, un bróker caro o un mal tratamiento fiscal pueden comerse años de rentabilidad. En España, los ETFs no tienen traspaso exento; los fondos indexados sí. Elige la estructura que encaje con tu horizonte."},
            {"heading": "5. Rebalancea con reglas", "body": "Puedes rebalancear cada año o cuando un peso se desvíe más de 5 puntos. Las reglas evitan decisiones emocionales. Rebalancear no es predecir: es mantener el riesgo que elegiste."},
        ],
    },
    {
        "slug": "leer-calendario",
        "title": "Cómo leer el calendario económico sin volverte loco",
        "subtitle": "Qué datos importan, cuáles son ruido y cómo interpretar una sorpresa.",
        "category": "Macro",
        "read_time": 8,
        "intro": "Cada semana se publican cientos de datos. La mayoría no mueve tu cartera. Estos son los que sí importan y la forma de leerlos sin confundir correlación con causalidad.",
        "sections": [
            {"heading": "1. Fíjate en la importancia y en la sorpresa", "body": "Un dato de importancia alta con una gran diferencia entre lo esperado y lo real mueve el mercado. Un dato que coincide con el consenso suele pasar desapercibido, aunque sea bueno o malo en términos absolutos."},
            {"heading": "2. Inflación y tipos son el eje", "body": "La inflación determina la política de tipos. Los tipos determinan la tasa de descuento de todos los activos. Por eso el CPI y las decisiones de la Fed o el BCE son los eventos más seguidos."},
            {"heading": "3. Empleo y actividad completan la foto", "body": "El NFP, el PMI y el PIB dicen si la economía acelera o se enfría. Un mercado laboral fuerte puede ser bueno para los beneficios y malo para los bonos. Depende del contexto."},
            {"heading": "4. Lee el pasado, pero piensa en el futuro", "body": "Los datos son fotografías del pasado. El mercado se mueve por lo que cree que pasará. Una inflación del 3 % puede ser positiva si el mercado esperaba el 3,5 %."},
            {"heading": "5. No operes el dato", "body": "La volatilidad de los primeros minutos es alta y las horquillas se amplían. Si eres inversor de largo plazo, el calendario sirve para entender el contexto, no para hacer trading de titulares."},
        ],
    },
    {
        "slug": "leer-etf",
        "title": "Cómo leer un ETF sin quedarte en el TER",
        "subtitle": "Índice, réplica, tracking difference, liquidez, divisa y fiscalidad. Lo que de verdad cambia tu resultado.",
        "category": "ETFs",
        "read_time": 9,
        "intro": "Dos ETFs que siguen el mismo índice pueden comportarse de forma distinta. El TER es solo una parte de la factura. Esta guía ordena las preguntas que conviene hacer antes de comprar.",
        "sections": [
            {"heading": "1. Identifica el índice y lo que realmente compra", "body": "Un ETF no es una clase de activo: es un envoltorio. Mira el índice, el número de posiciones, los pesos y la concentración. Un ETF de 1.500 empresas y otro de 50 no diversifican igual, aunque ambos se llamen «global»."},
            {"heading": "2. Distingue TER, tracking difference y costes ocultos", "body": "El TER es el coste anual declarado. La tracking difference es lo que el fondo se desvía de su índice después de todos los gastos. La horquilla bid-ask, la comisión del bróker y los impuestos se suman aparte. Un TER bajo con mala réplica puede ser más caro."},
            {"heading": "3. Comprueba la réplica y la liquidez", "body": "La réplica física compra los valores del índice; la sintética usa swaps. La física suele ser más transparente; la sintética puede reducir costes en mercados difíciles. Revisa el volumen, el tamaño del fondo y el spread antes de operar."},
            {"heading": "4. Mira la divisa y la cobertura", "body": "La divisa del fondo no es la divisa de los activos. Un ETF en euros puede invertir en dólares sin cubrir el tipo de cambio. La cobertura elimina parte de esa oscilación, pero añade coste y puede no ser perfecta."},
            {"heading": "5. Revisa domicilio, reparto y fiscalidad", "body": "El domicilio afecta a la retención de dividendos y a la declaración. Un ETF de acumulación reinvierte; uno de distribución paga. En España, los ETFs no tienen traspaso exento como los fondos. Comprueba tu caso con un asesor fiscal."},
            {"heading": "6. Lee la ficha antes que el gráfico", "body": "Busca el KIID o KID, la política de inversión, el benchmark, el TER, la réplica y la fecha de lanzamiento. Un histórico corto en un mercado alcista no demuestra que el producto sea robusto."},
        ],
    },
    {
        "slug": "riesgo-cartera",
        "title": "Cómo medir el riesgo de tu cartera",
        "subtitle": "Volatilidad, caída máxima, Sharpe, beta y correlación. Qué significan y qué no pueden decirte.",
        "category": "Cartera",
        "read_time": 11,
        "intro": "Una cartera puede subir y aun así tener un riesgo que no aguantarías. Estas métricas describen cómo se ha movido el conjunto, no cómo se moverá mañana. Se leen juntas, nunca por separado.",
        "sections": [
            {"heading": "1. La volatilidad mide oscilación, no probabilidad de perder", "body": "Es la desviación típica de los retornos diarios, anualizada. Un 18 % indica que la cartera oscila bastante, pero no dice cuándo ni cuánto perderás. Dos carteras con la misma volatilidad pueden tener caídas muy distintas."},
            {"heading": "2. La caída máxima muestra el peor escenario histórico", "body": "Es el mayor descenso desde un máximo hasta el siguiente mínimo. Sirve para preguntarte si habrías aguantado esa pérdida sin vender. No es una predicción: una caída futura puede ser mayor."},
            {"heading": "3. Sharpe y Sortino comparan retorno con riesgo", "body": "Sharpe resta la tasa libre de riesgo y divide entre la volatilidad total. Sortino solo penaliza la volatilidad negativa. Un Sharpe alto en un periodo alcista puede deberse a la suerte, no a la habilidad."},
            {"heading": "4. Beta y correlación explican cómo se mueve con el mercado", "body": "Beta mide la sensibilidad al S&P 500; correlación, la fuerza de esa relación. Una beta de 0,9 no garantiza caer menos en una crisis. La correlación cambia y suele subir cuando más necesitas diversificar."},
            {"heading": "5. La concentración es un riesgo que no sale en el gráfico", "body": "Si una posición pesa el 40 %, tu cartera depende de una empresa. Revisa pesos, sectores y países. El rebalanceo a pesos iguales es una referencia, no una obligación: puede aumentar el riesgo en activos caros o poco líquidos."},
            {"heading": "6. Los límites de mirar el pasado", "body": "Las métricas usan cierres históricos del snapshot, con pesos actuales y sin dividendos, comisiones, impuestos ni inflación. La serie puede arrastrar cierres de mercados cerrados. No son una auditoría ni una promesa de rentabilidad."},
        ],
    },
    {
        "slug": "leer-formularios-sec",
        "title": "Cómo leer los formularios de la SEC",
        "subtitle": "10-K, 10-Q, 8-K y Formulario 4: qué cuenta cada documento y dónde están las señales.",
        "category": "Fundamentos",
        "read_time": 10,
        "intro": "EDGAR es la fuente primaria de las empresas que cotizan en Estados Unidos. No hace falta leer 300 páginas: basta con saber qué documento responde a cada pregunta y dónde mirar.",
        "sections": [
            {"heading": "1. Empieza por el 10-K: el negocio y los riesgos", "body": "El informe anual describe cómo gana dinero la empresa, sus segmentos, competidores y factores de riesgo. Lee primero la descripción del negocio y los riesgos; después, los estados auditados y la discusión de la dirección. Es la foto más completa del ejercicio."},
            {"heading": "2. Sigue la evolución con el 10-Q", "body": "El trimestral actualiza ingresos, márgenes, deuda y guidance. Compara la misma línea con el trimestre del año anterior para separar estacionalidad de deterioro. No está auditado y puede contener estimaciones."},
            {"heading": "3. Usa el 8-K para hechos puntuales", "body": "Un cambio de CEO, una fusión, una quiebra o unos resultados precipitan un 8-K. No todos son malos. Lee el documento y el comunicado adjunto antes de reaccionar al titular: a veces el mercado sobrerreacciona."},
            {"heading": "4. Mira el Formulario 4 con contexto", "body": "Registra compras y ventas de directivos. Una compra relevante con dinero propio es más informativa que una venta, que puede ser diversificación, impuestos o un plan automático. Revisa el código de operación y el tamaño respecto a su participación."},
            {"heading": "5. Busca señales de alerta, no titulares", "body": "Cambios de auditor, reexpresiones de cuentas, ventas masivas de directivos, deuda que vence pronto o un lenguaje más defensivo en la discusión de la dirección. Una sola señal no es una tesis; varias que apuntan en la misma dirección, sí merecen atención."},
            {"heading": "6. Respeta los límites de EDGAR", "body": "No cubre a todos los emisores del mundo: las empresas extranjeras suelen presentar 20-F o 6-K. Los documentos pueden tardar en indexarse y el lenguaje jurídico no siempre es claro. Meridiano enlaza el original; no lo interpreta ni lo convierte en una recomendación."},
        ],
    },
]


SCREENS: list[dict] = [
    {
        "id": "calidad-precio",
        "name": "Calidad a buen precio",
        "description": "Empresas rentables, con deuda controlada y un PER que no exige perfección.",
        "filters": {"roe_min": 0.15, "pe_max": 25, "debt_equity_max": 1.2, "net_margin_min": 0.10},
        "why": "Busca la combinación clásica de calidad y valoración razonable. No es una recomendación: es una criba.",
    },
    {
        "id": "dividendos",
        "name": "Dividendos sostenibles",
        "description": "Yield por encima de la media, payout contenido y caja para pagarlo.",
        "filters": {"dividend_yield_min": 0.02, "payout_max": 0.70, "debt_equity_max": 1.5, "fcf_yield_min": 0.03},
        "why": "Prioriza la sostenibilidad del dividendo sobre el yield más alto. Un 8 % que se recorta no es renta.",
    },
    {
        "id": "crecimiento",
        "name": "Crecimiento razonable",
        "description": "Ingresos y beneficios creciendo, con un PEG que no se dispare.",
        "filters": {"revenue_growth_min": 0.10, "eps_growth_min": 0.10, "peg_max": 2.0, "pe_max": 40},
        "why": "Busca crecimiento, pero no a cualquier precio. El PEG pone el crecimiento en relación con el múltiplo.",
    },
    {
        "id": "compounder",
        "name": "Compounders",
        "description": "Márgenes altos, ROE alto y caja libre positiva. Negocios que reinvierten bien.",
        "filters": {"roe_min": 0.18, "gross_margin_min": 0.40, "fcf_yield_min": 0.02, "revenue_growth_min": 0.05},
        "why": "El interés compuesto necesita negocios que generen caja y puedan reinvertirla a buenos retornos.",
    },
    {
        "id": "valor",
        "name": "Valor profundo",
        "description": "Múltiplos bajos, caja libre alta y balance saneado. Con filtro de trampas.",
        "filters": {"pe_max": 15, "pb_max": 2.0, "fcf_yield_min": 0.05, "debt_equity_max": 1.0},
        "why": "El value clásico exige un descuento grande y un balance que aguante. Sin calidad, el descuento puede ser una trampa.",
    },
]


PRO_MAP: list[dict] = [
    {
        "area": "Mercados y cotizaciones",
        "investing": "Índices, acciones, ETFs, divisas, cripto, materias primas, bonos, futuros y certificados. Datos gratuitos con retraso; tiempo real y más cobertura en Pro.",
        "meridiano": "Índices, 50 acciones, 19 ETFs, 8 cripto, 11 divisas, 11 materias primas y 9 bonos. Cotizaciones de Yahoo Finance con retraso, procedencia visible y respaldo simulado por activo.",
        "limit": "Solo hay futuros de materias primas; no hay certificados ni datos licenciados. Yahoo Finance es una fuente gratuita y no oficial; no es un terminal de ejecución.",
    },
    {
        "area": "Screener de acciones",
        "investing": "Más de 160.000 acciones, 167 métricas en Pro, pantallas predefinidas, vistas personalizadas y exportación CSV.",
        "meridiano": "50 acciones del universo live, más de 30 métricas y 19 filtros numéricos explicados: valoración, calidad, crecimiento, dividendo, consenso, propiedad institucional, beta, RSI y retorno. URL compartible y CSV.",
        "limit": "Universo acotado de 50 acciones y datos de Yahoo con retraso. No pretende cubrir el mercado global.",
    },
    {
        "area": "Ficha de activo",
        "investing": "Cotización, gráfico, estadísticas, estados financieros, análisis técnico, noticias, valor razonable y salud financiera (parte en Pro).",
        "meridiano": "Ficha completa con gráfico interactivo, 30+ métricas explicadas, valor razonable con supuestos, salud financiera propia, señales, comparación y pestañas Pro de analistas, resultados, dividendos, propiedad, opciones y formularios SEC.",
        "limit": "Estados financieros simplificados a cuatro ejercicios. Sin transcripciones ni informes PDF institucionales.",
    },
    {
        "area": "Datos Pro gratuitos",
        "investing": "Consenso de analistas, objetivos de precio, estimaciones, dividendos, propiedad institucional, resultados y cadenas de opciones dentro de Pro.",
        "meridiano": "Consenso y objetivos, estimaciones de BPA e ingresos, cambios de rating, historial y crecimiento de dividendos, propiedad institucional, resultados, opciones con griegas bajo demanda y formularios SEC con enlace a EDGAR. Gratis y con la fuente visible.",
        "limit": "Datos de Yahoo Finance, no licenciados, con retraso y cobertura limitada al universo. Sin transcripciones ni estimaciones propias. Las griegas son una aproximación con Black-Scholes.",
    },
    {
        "area": "Valor razonable y salud",
        "investing": "InvestingPro combina 17 modelos de valoración, fair value, health score, ProTips y comparación con el sector.",
        "meridiano": "Tres modelos visibles (DCF, múltiplo y dividendos), rango bajo/base/alto, salud 0-100 con cuatro pilares y fórmulas a la vista.",
        "limit": "Modelos educativos, no calificaciones profesionales. Los supuestos son fijos y simplificados.",
    },
    {
        "area": "Gráficos y análisis técnico",
        "investing": "Gráficos en vivo, indicadores, resumen técnico, puntos pivote, Fibonacci, patrones de velas y análisis con IA en Pro.",
        "meridiano": "Gráfico SVG interactivo, rangos 1M-5A, RSI, medias de 50/200, beta, volatilidad, drawdown y Sharpe. Cada indicador explicado.",
        "limit": "Sin velas, sin indicadores configurables ni análisis técnico avanzado en tiempo real.",
    },
    {
        "area": "Calendarios",
        "investing": "Económico, de resultados, dividendos, splits, IPO y vencimiento de futuros. Filtros por país, importancia y fecha.",
        "meridiano": "Calendario macro editorial de 12 eventos + resultados y dividendos reales del universo, con filtros por tipo, país e importancia. Cada evento explica qué mirar.",
        "limit": "El macro sigue siendo editorial y no un feed en tiempo real. Los eventos corporativos dependen de Yahoo y pueden cambiar de fecha; no incluimos splits, IPO ni futuros.",
    },
    {
        "area": "Cartera y watchlist",
        "investing": "Watchlist ilimitada en Pro, cartera, alertas de precio, seguimiento de dividendos y sincronización con la app.",
        "meridiano": "Watchlist local, cartera de práctica con precios de mercado y 10.000 $ iniciales, P&L, pesos, historial, gráfico, alertas de precio sin cuenta y copia de seguridad JSON. Todo se guarda en tu navegador.",
        "limit": "Las alertas se comprueban con Meridiano abierto: no hay push ni sincronización entre dispositivos. No se conecta a brókers ni ejecuta órdenes.",
    },
    {
        "area": "Noticias y análisis",
        "investing": "Noticias de mercado, análisis, opinión, transcripciones, ratings de analistas y noticias Pro.",
        "meridiano": "Titulares reales de Yahoo Finance con enlace a la fuente original + briefings editoriales propios. Sin anuncios ni muro de pago.",
        "limit": "No producimos noticias: los titulares son de terceros y pueden contener errores o sesgo. No es un feed en tiempo real.",
    },
    {
        "area": "Academia",
        "investing": "Academia con cursos, guías, webinars y artículos sobre acciones, cripto, análisis y estadísticas.",
        "meridiano": "Glosario de 89 términos, 6 guías largas, calculadoras, checklist y modo “Explícame” en toda la app.",
        "limit": "Contenido más compacto y centrado en fundamentos. Sin certificaciones ni webinars.",
    },
    {
        "area": "IA y señales",
        "investing": "ProPicks AI, WarrenAI, análisis de gráficos con IA, ProTips y carteras de billionaires basadas en 13F.",
        "meridiano": "Señales deterministas y explicables, pantallas con criterios visibles y un buscador de conceptos. Sin promesas de IA.",
        "limit": "No hay IA generativa ni predicciones. Preferimos mostrar la fórmula antes que una caja negra.",
    },
    {
        "area": "Publicidad y precio",
        "investing": "Modelo freemium: gratis con anuncios; Pro y Pro+ de pago, con descuentos promocionales frecuentes.",
        "meridiano": "Gratis, sin anuncios, sin enlaces de afiliado y sin venta de datos. Todo se lee sin registro y las alertas también son locales. Código abierto, instalable como PWA y con snapshot generado desde Yahoo Finance y Binance.",
        "limit": "El proyecto es educativo y no tiene soporte comercial ni datos licenciados.",
    },
]


PRINCIPLES: list[dict] = [
    {
        "number": "01",
        "title": "Primero el dato, luego la opinión",
        "body": "Cada cifra tiene una definición, una fórmula y una advertencia. Si no sabes de dónde sale, no la uses.",
    },
    {
        "number": "02",
        "title": "Sin muros de pago para entender",
        "body": "El screener, las métricas, el valor razonable y el glosario están abiertos. No hay versión “premium” de la explicación.",
    },
    {
        "number": "03",
        "title": "El contexto manda",
        "body": "Un PER de 12× no es barato en todos los sectores. Un dividendo del 8 % no es rentable si se recorta. Comparamos y explicamos.",
    },
    {
        "number": "04",
        "title": "Rendimiento y accesibilidad",
        "body": "Sin frameworks pesados, sin anuncios, sin rastreadores. Funciona en móvil, tablet y ordenador, con teclado y lector de pantalla.",
    },
]
