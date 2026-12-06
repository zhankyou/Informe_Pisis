# -*- coding: utf-8 -*-
"""Catálogo de indicadores (única fuente para la página, el Excel y el Anexo 3).

* cobertura: los diligencia cada territorio (con su código de ingreso) cada mes.
* componentes: los diligencia la coordinación cada mes para todo el municipio.
``absoluto`` = el indicador es un número (no lleva denominador ni porcentaje).
"""

COBERTURA = [{'id': 1,
  'seccion': 'INDICADORES DE ATENCIÓN A GESTANTES',
  'nombre': 'Proporción de gestantes con captación temprana al control prenatal',
  'descripcion': 'Mide el porcentaje de gestantes que ingresan al control prenatal antes de las 12 semanas de '
                 'gestación, en relación con el total de gestantes identificadas por los EBS en el territorio.',
  'formula': '(N.° de gestantes con primera consulta prenatal antes de la semana 10 / N.° total de gestantes '
             'identificadas por los EBS) × 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 2,
  'seccion': 'INDICADORES DE ATENCIÓN A GESTANTES',
  'nombre': 'Proporción de gestantes con tamizaje para VIH, Sífilis y Hepatitis B',
  'descripcion': 'Porcentaje de gestantes a quienes los EBS gestionaron o realizaron los tres tamizajes '
                 'simultáneos (VIH, Sífilis y Hepatitis B) durante el período de seguimiento.',
  'formula': '(N.° de gestantes con tamizaje simultáneo para VIH, Sífilis y Hepatitis B / N.° total de gestantes '
             'identificadas por los EBS) × 100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 3,
  'seccion': 'INDICADORES DE ATENCIÓN A GESTANTES',
  'nombre': 'Proporción de gestantes con tamizaje para VIH',
  'descripcion': 'Porcentaje de gestantes identificadas por los EBS que cuentan con prueba de tamizaje para VIH '
                 'durante la gestación.',
  'formula': '(N.° de gestantes con tamizaje para VIH / N.° total de gestantes identificadas por los EBS) × 100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 4,
  'seccion': 'INDICADORES DE ATENCIÓN A GESTANTES',
  'nombre': 'Proporción de gestantes con tamizaje para Sífilis',
  'descripcion': 'Porcentaje de gestantes identificadas por los EBS que cuentan con prueba de tamizaje para '
                 'Sífilis durante la gestación.',
  'formula': '(N.° de gestantes con tamizaje para Sífilis / N.° total de gestantes identificadas por los EBS) × '
             '100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 5,
  'seccion': 'INDICADORES DE ATENCIÓN A GESTANTES',
  'nombre': 'Proporción de gestantes con tamizaje para Hepatitis B',
  'descripcion': 'Porcentaje de gestantes identificadas por los EBS que cuentan con prueba de tamizaje para '
                 'Hepatitis B durante la gestación.',
  'formula': '(N.° de gestantes con tamizaje para Hepatitis B / N.° total de gestantes identificadas por los EBS) '
             '× 100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 6,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de niñas y niños con atención por enfermería, medicina general o especializada en '
            'pediatría o medicina familiar – Primera infancia',
  'descripcion': 'Porcentaje de niñas y niños en primera infancia (0 a 5 años) del territorio a cargo de los EBS '
                 'que recibieron atención por los perfiles definidos.',
  'formula': '(N.° de niñas y niños de 0 a 5 años con atención según esquema / N.° total de niñas y niños de 0 a '
             '5 años identificados) × 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 7,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de niñas y niños con atención por enfermería, medicina general o especializada en '
            'pediatría o medicina familiar – Infancia',
  'descripcion': 'Porcentaje de niñas y niños en infancia (6 a 11 años) del territorio a cargo de los EBS que '
                 'recibieron atención.',
  'formula': '(N.° de niñas y niños de 6 a 11 años con atención según esquema / N.° total de niñas y niños de 6 a '
             '11 años identificados) × 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 8,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de adolescentes con atención por enfermería, medicina general o medicina familiar',
  'descripcion': 'Porcentaje de adolescentes (12 a 17 años) del territorio a cargo de los EBS que recibieron '
                 'atención.',
  'formula': '(N.° de adolescentes de 12 a 17 años con atención / N.° total de adolescentes de 12 a 17 años '
             'identificados) × 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 9,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de jóvenes con atención por medicina general o medicina familiar',
  'descripcion': 'Porcentaje de jóvenes (18 a 28 años) del territorio a cargo de los EBS que recibieron atención.',
  'formula': '(N.° de jóvenes de 18 a 28 años con atención / N.° total de jóvenes de 18 a 28 años identificados) '
             '× 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 10,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de adultos con atención por medicina general o medicina familiar',
  'descripcion': 'Porcentaje de personas adultas (29 a 59 años) del territorio a cargo de los EBS que recibieron '
                 'atención.',
  'formula': '(N.° de adultos de 29 a 59 años con atención / N.° total de adults de 29 a 59 años identificados) × '
             '100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 11,
  'seccion': 'COBERTURAS DE ATENCIÓN POR MOMENTO DE CURSO DE VIDA',
  'nombre': 'Cobertura de personas adultas mayores con atención por medicina general o medicina familiar',
  'descripcion': 'Porcentaje de personas adultas mayores (60 años o más) del territorio a cargo de los EBS que '
                 'recibieron atención.',
  'formula': '(N.° de adultos mayores de 60 años o más con atención / N.° total de adultos mayores identificados) '
             '× 100',
  'fuente': 'RIPS – SI-APS componente poblacional / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 12,
  'seccion': 'INDICADORES DE DETECCIÓN TEMPRANA DE CÁNCER',
  'nombre': 'Proporción de mujeres entre 25 y 65 años tamizadas para cáncer de cuello uterino',
  'descripcion': 'Porcentaje de mujeres de 25 a 65 años identificadas por los EBS que tienen registro de tamizaje '
                 'en el período.',
  'formula': '(N.° de mujeres de 25 a 65 años con tamizaje / N.° total de mujeres de 25 a 65 años identificadas) '
             '× 100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 13,
  'seccion': 'INDICADORES DE DETECCIÓN TEMPRANA DE CÁNCER',
  'nombre': 'Proporción de mujeres entre 50 y 69 años tamizadas para cáncer de mama',
  'descripcion': 'Porcentaje de mujeres de 50 a 69 años identificadas por los EBS que cuentan con mamografía de '
                 'tamizaje en los dos años previos.',
  'formula': '(N.° de mujeres de 50 a 69 años con mamografía / N.° total de mujeres de 50 a 69 años '
             'identificadas) × 100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 14,
  'seccion': 'INDICADORES DE DETECCIÓN TEMPRANA DE CÁNCER',
  'nombre': 'Proporción de hombres mayores de 50 años con tamizaje de oportunidad para cáncer de próstata',
  'descripcion': 'Porcentaje de hombres mayores de 50 años identificados por los EBS a quienes se realizó '
                 'tamizaje combinado de PSA y tacto rectal.',
  'formula': '(N.° de hombres > 50 años con tamizaje combinado / N.° total de hombres > 50 años identificados) × '
             '100',
  'fuente': 'RIPS – SI-APS / Resolución 3280 de 2018',
  'absoluto': False},
 {'id': 15,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de vacunación con BCG en recién nacidos',
  'descripcion': 'Porcentaje de recién nacidos vivos identificados por los EBS que tienen registro de vacuna BCG '
                 'aplicada.',
  'formula': '(N.° de recién nacidos con BCG aplicada / N.° total de recién nacidos vivos identificados) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 16,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de tercera dosis de Pentavalente en menores de 1 año',
  'descripcion': 'Porcentaje de niños y niñas menores de 1 año identificados por los EBS que tienen esquema '
                 'completo de Pentavalente.',
  'formula': '(N.° de menores de 1 año con 3 dosis de Pentavalente / N.° total de menores de 1 año identificados) '
             '× 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 17,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de Triple Viral (SRP) en niños de 1 año',
  'descripcion': 'Porcentaje de niños y niñas de 1 año de edad identificados por los EBS que tienen registro de '
                 'vacuna Triple Viral.',
  'formula': '(N.° de niños de 1 año con vacuna Triple Viral / N.° total de niños de 1 año identificados) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 18,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de Primer Refuerzo (DPT y Polio) a los 18 meses',
  'descripcion': 'Porcentaje de niños y niñas de 18 meses identificados por los EBS que tienen aplicado el primer '
                 'refuerzo de DPT y Polio.',
  'formula': '(N.° de niños de 18 meses con primer refuerzo DPT y Polio / N.° total de niños de 18 meses '
             'identificados) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 19,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de Segundo Refuerzo (DPT, Polio y SRP) a los 5 años',
  'descripcion': 'Porcentaje de niños y niñas de 5 años identificados por los EBS que tienen aplicado el segundo '
                 'refuerzo de DPT, Polio y Triple Viral.',
  'formula': '(N.° de niños de 5 años con segundo refuerzo / N.° total de niños de 5 años identificados) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 20,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de Vacuna contra el Virus del Papiloma Humano (VPH)',
  'descripcion': 'Porcentaje de niñas y niños en el grupo de edad objetivo identificados por los EBS que cuentan '
                 'con esquema completo de VPH.',
  'formula': '(N.° de personas en grupo objetivo con esquema completo VPH / N.° total de personas en grupo '
             'objetivo identificadas) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False},
 {'id': 21,
  'seccion': 'INDICADORES DEL PROGRAMA AMPLIADO DE INMUNIZACIONES – PAI',
  'nombre': 'Cobertura de vacunación con Toxoide Tetánico/Diftérico (Td) en mujeres en edad fértil (MEF)',
  'descripcion': 'Porcentaje de mujeres en edad fértil (10 a 49 años) identificadas por los EBS que tienen '
                 'esquema vigente de vacuna Td.',
  'formula': '(N.° de MEF de 10 a 49 años con esquema Td vigente / N.° total de MEF de 10 a 49 años '
             'identificadas) × 100',
  'fuente': 'PAIWEB / SI-APS',
  'absoluto': False}]

COMPONENTES = [{'id': 1,
  'seccion': 'COMPONENTE POBLACIONAL MARCO PLAN DE CUIDADO PRIMARIO',
  'nombre': 'Hogares atendidos por los equipos básicos de salud',
  'descripcion': 'Este indicador evalúa el número de hogares atendidos por los equipos básicos de salud.',
  'formula': 'Números de hogares atendidos por los equipos básicos de salud.',
  'fuente': 'SI APS',
  'absoluto': True},
 {'id': 2,
  'seccion': 'COMPONENTE DE GESTIÓN TÉCNICA',
  'nombre': 'Porcentaje de Equipos básicos de salud conformados',
  'descripcion': 'Evalúa el numero de equipos básicos de salud conformados.',
  'formula': 'Numerador: Número de equipos básicos de salud conformados. / Denominador: Número de equipos básicos '
             'asignados. X100',
  'fuente': 'PISIS',
  'absoluto': False},
 {'id': 3,
  'seccion': 'COMPONENTE DE GESTIÓN TÉCNICA',
  'nombre': 'Porcentaje de Territorios con operación de equipos básicos de salud',
  'descripcion': 'Este indicador calcula el número de territorios identificados donde operan los equipos básicos '
                 'de salud',
  'formula': 'Numerador: Número de territorios donde operan los equipos básicos de salud. / Denominador: Número '
             'de territorios a intervenir X 100',
  'fuente': 'PISIS',
  'absoluto': False},
 {'id': 4,
  'seccion': 'COMPONENTE FINANCIERO',
  'nombre': 'Ejecución de recursos',
  'descripcion': 'Evalúa la ejecución de los recursos asignados para el desarrollo de los equipos básicos de '
                 'salud dentro del marco normativo',
  'formula': 'Numerador: Recursos ejecutados / Denominador: Recursos asignados x 100',
  'fuente': 'PISIS',
  'absoluto': False},
 {'id': 5,
  'seccion': 'COMPONENTE FINANCIERO',
  'nombre': 'Porcentaje de rendimientos financieros',
  'descripcion': 'Compara los rendimientos obtenidos con los recursos transferidos, el tiempo de ejecucion del '
                 'recurso y resultado final de ejecución.',
  'formula': 'Numerador: Rendimientos reintegrados. / Denominador: Rendimientos financieros generados X 100',
  'fuente': 'PISIS',
  'absoluto': False}]

CATALOGOS = {"cobertura": COBERTURA, "componentes": COMPONENTES}
TERRITORIOS = [f"T{i:02d}" for i in range(1, 65)]
