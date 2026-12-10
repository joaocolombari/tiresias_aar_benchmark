# Revisao da literatura selecionada

## Escopo e criterio de leitura

Este documento registra a leitura dos 37 textos completos selecionados no
screening (`SCREENING.md`): os 24 de Prioridade A e os de Prioridade B e C
usados para fechar lacunas. A selecao vem de duas consultas
executadas em Web of Science e Scopus e tratadas como uma unica revisao:

- **Consulta 1 (AAR e augmented hearing):** trabalhos que usam o vocabulario de
  AAR, hearables e aparelhos auditivos com realidade aumentada.
- **Consulta 2 (dispositivos dirigidos pelo ouvinte):** aparelhos auditivos e
  hearables cujo ganho, beamforming ou extracao e controlado por orientacao da
  cabeca, olhar ou decodificacao de atencao (AAD), em geral sem usar a sigla
  AAR.

As strings completas, a contabilidade e os criterios estao em `SCREENING.md`.
Os PDFs da Consulta 1 estao em `papers/` e os da Consulta 2 em
`complementary_search/`.

A revisao foi orientada pelo estudo JAES planejado neste repositorio: um
benchmark computacional de reforco auditivo guiado pela orientacao da cabeca,
com uma cena acustica preservada e estimativas de fontes separadas adicionadas a
ela com ganhos escalares. O foco e caracterizar a escolha de `sigma`, a geometria
das fontes e a tolerancia do sistema ao atraso, vazamento, supressao do alvo,
distorcao e erro espacial de separadores reais.

As limitacoes abaixo sao relativas a esse objetivo. Um artigo pode ser forte em
seu proprio escopo e ainda assim nao responder a pergunta do benchmark. Os
rotulos de uso significam:

- **Fundamentacao:** define o problema, a arquitetura ou a motivacao.
- **Metodo relacionado:** oferece algoritmo, dataset ou protocolo que pode ser
  comparado ou adaptado.
- **Contexto:** ajuda a interpretar o sistema, mas nao sustenta sua avaliacao
  principal.

## Visao temporal resumida

| Periodo | Mudanca principal na literatura | Implicacao para o trabalho |
|---|---|---|
| 2002-2004 | AAR surge como sobreposicao coerente de som real e virtual em sistemas vestiveis. | Fundamenta a soma entre cena real e componente processado. |
| 2018-2019 | A area passa a discutir intencao, personalizacao, plausibilidade e diferentes significados de AAR. Em paralelo, olhar e cabeca passam a dirigir beams ou ganhos por fonte, com realce idealizado, e aparece o compromisso entre largura do beam e erro de orientacao. | Justifica o controle comportamental, mas alerta que orientacao nao equivale automaticamente a atencao; antecipa o papel de `sigma` como compromisso entre seletividade e robustez. |
| 2020-2021 | Manipulacao por fonte, remixagem binaural e separacao com preservacao espacial tornam-se tecnicamente concretas. AAD passa a ser avaliado como controlador de sistema (modelo formal de ganho, beamformer binaural com componentes oraculo e estimados). | Fornece a base mais direta para o modelo de reforco, para os diagnosticos de ITD/ILD e para a decomposicao oraculo/real. |
| 2022-2023 | Surgem revisoes abrangentes, benchmarks egocentricos, separacao por regiao e sinteses sobre movimento da cabeca; estudos em conversa natural medem a subestimacao da cabeca e o custo de descartar a cena. | Mostra a necessidade de avaliar geometria, movimento e dados realistas de forma conjunta e fornece faixas de erro de orientacao. |
| 2024-2025 | Sistemas causais, interfaces naturais, datasets realistas, controle por campo de visao, leis de ganho por falante para S fontes e sistemas fechados com separacao e AAD. | Define comparadores e requisitos de latencia, mas em geral produz um alvo, uma regiao ou um ganho abstrato, nao objetos de fala independentes sobre a cena. |
| 2026 | Modelos recentes enfatizam preservacao binaural, controle simultaneo de varias classes e requisitos de acuracia/latencia do controle. | Limita alegacoes de pioneirismo; a novidade deve estar no envelope de requisitos e na politica geometrica, nao no controle independente em si. |

## 2002

### Muller-Tomfelde - *Hybrid Sound Reproduction in Audio-Augmented Reality*

**Pontos principais.** O artigo propoe reproducao hibrida por alto-falante e
monitor intra-auricular. A cena ouvida e explicitamente tratada como a
superposicao, em cada orelha, do caminho acustico publico e do sinal privado do
fone. Uma aplicacao de acustica de salas divide uma resposta ao impulso entre os
dois meios de reproducao.

**Relacao com o nosso trabalho.** E um antecedente conceitual direto da nossa
saida `cena ao vivo + reforco privado`. O texto ajuda a mostrar que a arquitetura
aditiva nao e apenas uma forma de pos-processamento offline: ela pertence a uma
linhagem de AAR que preserva acesso ao ambiente e sobrepoe um componente
individualizado.

**Pontos fortes.** Formula claramente a superposicao por orelha e discute os
efeitos reais de sala, dispositivo e vazamento acustico. Tambem reconhece a
tensao entre reproducao publica compartilhada e sinal privado personalizado.

**Pontos fracos para o nosso objetivo.** E uma demonstracao de reproducao, nao
de separacao ou selecao de fontes. Nao ha modelo de intencao, benchmark de fala,
controle independente de objetos nem avaliacao sistematica de atraso e erro.

**Uso recomendado:** fundamentacao historica secundaria. PDF:
`papers/Hybrid_Sound_Reproduction_in_Audio-Augmented_Reality.pdf`.

## 2004

### Harma et al. - *Augmented Reality Audio for Mobile and Wearable Appliances*

**Pontos principais.** O artigo define AAR movel como a combinacao de uma
representacao pseudoacustica do ambiente, capturada por microfones binaurais,
com objetos sonoros virtuais. Apresenta uma arquitetura completa de headset,
captura, renderizacao binaural e interacao. Nos testes, fontes virtuais
renderizadas com respostas individualizadas ou genericas puderam ser dificeis
de distinguir de fontes reais em determinadas condicoes.

**Relacao com o nosso trabalho.** E a referencia historica mais importante para
definir AAR como fusao de ambiente real e conteudo controlado. A nossa
formulacao difere porque o componente adicionado e uma estimativa de uma fonte
que ja pertence a cena, e nao apenas um novo objeto sintetico.

**Pontos fortes.** Integra conceito, hardware, renderizacao e avaliacao
perceptual. A distincao entre ambiente natural, pseudoacustico e virtual ajuda a
descrever corretamente a cadeia de sinal.

**Pontos fracos para o nosso objetivo.** O ambiente real e essencialmente
repassado, enquanto o controle recai sobre objetos virtuais. O artigo nao
decompoe a cena real em fontes, nao avalia separadores e reflete limitacoes de
hardware e conectividade de sua epoca.

**Uso recomendado:** citacao obrigatoria na definicao de AAR. PDF:
`papers/Augmented reality audio for mobile and wearable appliances.pdf`.

## 2018

### Korzepa et al. - *Modeling User Intents as Context in Smartphone-Connected Hearing Aids*

**Pontos principais.** Este position paper argumenta que preferencias de
usuarios de aparelhos auditivos variam entre pessoas e situacoes. Smartphones e
aparelhos conectados poderiam reunir contexto acustico, comportamental e
geografico para adaptar configuracoes e inferir intencoes situacionais.

**Relacao com o nosso trabalho.** Sustenta a ideia geral de que uma pista
comportamental pode controlar o processamento auditivo. Tambem ajuda a
posicionar orientacao da cabeca como uma fonte de contexto, e nao como uma
medida direta e universal de atencao.

**Pontos fortes.** Coloca a variacao intraindividual e o uso cotidiano no centro
do problema. Evita a suposicao de uma configuracao unica para todos os cenarios.

**Pontos fracos para o nosso objetivo.** Nao implementa nem avalia um estimador
de intencao. As propostas sao amplas, e os exemplos observacionais nao definem
como contexto deve ser convertido em ganho de fonte.

**Uso recomendado:** contexto de personalizacao e intencao. PDF:
`papers/Modeling User Intents as Context in Smartphone-Connected Hearing Aids.pdf`.

### Brandenburg et al. - *Plausible Augmentation of Auditory Scenes Using Dynamic Binaural Synthesis for Personalized Auditory Realities*

**Pontos principais.** O trabalho descreve uma cadeia de decomposicao,
representacao por objetos, manipulacao e recomposicao da cena. Sua contribuicao
experimental concentra-se na sintese dinamica de BRIRs a partir de medidas
espacialmente esparsas e em testes de plausibilidade durante movimento. Os
autores destacam externalizacao, estabilidade de localizacao e coloracao como
dimensoes criticas.

**Relacao com o nosso trabalho.** A arquitetura conceitual e quase isomorfa ao
pipeline pretendido: separar a cena, manipular objetos e recompo-la. Alem disso,
justifica usar respostas medidas e avaliar se resultados se mantem entre
geometrias e HATS.

**Pontos fortes.** Une uma visao de sistema a uma avaliacao perceptual de
renderizacao dinamica. Mostra que coerencia com a sala e com o movimento e parte
do problema, nao um detalhe posterior.

**Pontos fracos para o nosso objetivo.** A separacao aparece como bloco futuro;
nao e implementada ou perturbada. O estudo avalia principalmente sintese de
BRIR e plausibilidade, sem caracterizar atraso, vazamento ou controle por
intencao.

**Uso recomendado:** fundamentacao arquitetural e de renderizacao. PDF:
`papers/Plausible Augmentation of Auditory Scenes Using Dynamic Binaural Synthesis for Personalized Auditory Realities.pdf`.

### Grimm, Kayser, Hendrikse, Hohmann - *A gaze-based attention model for spatially-aware hearing aids*

**Pontos principais.** Artigo curto (ITG Speech Communication, Oldenburg,
outubro de 2018, pp. 231-234; os registros indexados dao 2020, mas o PDF traz
2018). O olhar e estimado por EOG somado ao rastreamento da cabeca. A
distribuicao de direcoes de chegada (SVM sobre GCC-PHAT, integracao de 1 s) e
ajustada por quatro gaussianas sobre o azimute, uma por fonte. A atencao a cada
fonte e obtida avaliando essas gaussianas no angulo do olhar e normalizando
(naive Bayes), com filtro passa-baixa de 1 s. O realce e **idealizado**:
aplica-se 12 dB de atenuacao diretamente aos sinais das fontes, seja mantendo
apenas a fonte mais atendida, seja atenuando as que tem probabilidade abaixo de
10%. Dados de Hendrikse et al. 2018: 14 normo-ouvintes, quatro falantes
simultaneos a +-15 e +-45 graus, Ambisonics de 7a ordem. Beneficio de SNR de ate
7 dB com atencao guiada e cerca de 6 dB com cena animada, prejudicial sem
imagem (erro de classificacao proximo de 50%).

**Relacao com o nosso trabalho.** E o precedente conceitual mais proximo de uma
gaussiana sobre o azimute que liga a direcao do ouvinte ao peso de cada fonte.
A diferenca essencial e o significado do parametro: em Grimm as gaussianas
modelam a incerteza de localizacao de cada fonte (largura estimada), enquanto o
nosso `sigma` e uma largura de atencao projetada, varrida e otimizada em funcao
da separacao angular. O realce ideal deles equivale ao nosso oraculo sem
atraso nem vazamento.

**Pontos fortes.** Formula explicitamente a atencao como probabilidade por fonte
derivada de geometria; usa cena realista com quatro falantes e condicoes visuais
diferentes; reconhece o compromisso entre constante de integracao e erro.

**Pontos fracos para o nosso objetivo.** Realce idealizado, cena anecoica,
orientacao da cabeca ignorada na analise acustica, saida quase binaria
(selecao + 12 dB), sem separador real, sem varredura de atraso ou vazamento, sem
metricas de preservacao espacial e sem testes perceptuais.

**Uso recomendado:** **Fundamentacao**, citacao obrigatoria como precedente
direto da ponderacao gaussiana por azimute; deixar claro que a nossa gaussiana e
politica de ganho, nao modelo de incerteza de DOA. PDF:
`complementary_search/A_gaze-based_attention_model_for_spatially-aware_hearing_aids.pdf`.

## 2019

### Krzyzaniak et al. - *Six Types of Audio that DEFY Reality!*

**Pontos principais.** O artigo demonstra que AAR vinha sendo usado para
conceitos diferentes e propoe uma taxonomia descritiva: objetos fisicos
encantados, mistura deliberada de som acustico e digital, sobreposicao de dados,
objetos sonoros digitais posicionados, modificacao digital em tempo real e
telepresenca.

**Relacao com o nosso trabalho.** Evita uma definicao vaga de AAR. Nosso sistema
se encontra principalmente na modificacao da cena em tempo real e na mistura
deliberada do ambiente com objetos derivados das fontes reais.

**Pontos fortes.** Explicita a polissemia do termo e organiza exemplos que
normalmente seriam tratados como equivalentes.

**Pontos fracos para o nosso objetivo.** As categorias se sobrepoem e nao foram
concebidas como requisitos de engenharia. O artigo nao oferece modelo de sinal,
algoritmo ou validacao de realce de fala.

**Uso recomendado:** definicao e delimitacao terminologica. PDF:
`papers/Six types of audio that DEFY reality! A taxonomy of audio augmented reality with examples.pdf`.

### Giuliani e Brayda - *The Effect of Symmetric and Asymmetric Directional Binaural Listening on Speech Understanding with Surrounding Cocktail Party Noise*

**Pontos principais.** Quinze participantes com audicao normal realizaram uma
tarefa de limiar de recepcao de fala com fontes a 0, 90, 180 e 270 graus. Foram
comparadas escuta livre, omnidirecional, direcional simetrica e direcional
assimetrica. A vantagem do processamento dependeu fortemente da direcao: a
configuracao assimetrica reduziu algumas desvantagens da diretividade simetrica.

**Relacao com o nosso trabalho.** Fornece evidencia perceptual de que a utilidade
de uma politica espacial nao pode ser resumida por um unico SNR medio. A posicao
absoluta e a separacao entre fontes precisam variar no benchmark.

**Pontos fortes.** Avaliacao perceptual controlada, comparacao binaural e
resultados separados por direcao.

**Pontos fracos para o nosso objetivo.** Amostra pequena e apenas ouvintes com
audicao normal. O arranjo usa quatro direcoes fixas e filtros direcionais, nao
estimativas independentes de fontes ou controle continuo por orientacao.

**Uso recomendado:** motivacao perceptual para a grade geometrica. PDF:
`papers/The effect of symmetric and asymmetric directional binaural listening on speech understanding with surrounding cocktail party noise.pdf`.

### Hladek, Porr, Naylor, Lunner, Brimijoin - *On the Interaction of Head and Gaze Control With Acoustic Beam Width of a Simulated Beamformer in a Two-Talker Scenario*

**Pontos principais.** (Trends in Hearing 23, 2019.) Um beam simulado,
independente da frequencia, e aplicado como atenuacao por alto-falante em um anel
de 12 caixas, preservando integralmente as propriedades espaciais. Duas larguras
(WIDE, 8 dB; NARROW, 12 dB de atenuacao do ruido vs OMNI) e dois controles
(cabeca, Vicon a 100 Hz; olhar, Pupil Labs a 60 Hz). Latencia da cadeia estimada
em cerca de 32 ms, sem medicao formal. 17 participantes (normo-ouvintes a perda
moderada) repetem digitos apresentados a cada 1,5 s a +-30 graus, com troca
imprevisivel a cada 3-6 ensaios. O nivel e normalizado para 84,4% por largura,
de modo que o beneficio absoluto do beam nao e medido. Com alvo estatico, o erro
RMS do olhar (7,8 graus) e menor que o da cabeca (16,9 graus) e o olhar supera a
cabeca apenas com beam estreito; o ganho cresce com a subestimacao da cabeca
(r = 0,85). Na troca de alvo, o olhar erra mais (58 vs 44 graus), a cabeca supera
o olhar nas duas larguras e WIDE HEAD e a melhor condicao. Recuperacao completa
em 1,5 s.

**Relacao com o nosso trabalho.** E o precedente psicoacustico mais claro do
compromisso que `sigma` representa: beam estreito suprime mais, mas perde alvos
fora do eixo e penaliza erro de orientacao; beam largo e robusto, mas suprime
menos. O artigo observa que a largura era constante nos estudos anteriores. A
atenuacao por direcao de fonte, com cena espacial preservada, e analoga a um
ganho por objeto com fonte conhecida.

**Pontos fortes.** Isola comportamento de movimento; mede erros de orientacao
reais da cabeca e do olhar; mostra grande variabilidade individual de estrategia
de cabeca; fornece numeros de subestimacao utilizaveis como perturbacao.

**Pontos fracos para o nosso objetivo.** So duas larguras e dois alvos fixos;
fontes conhecidas (sem separacao, sem vazamento); atraso nao varrido; nivel
normalizado impede ler o beneficio total; ganho nao e funcao continua do angulo
cabeca-fonte.

**Uso recomendado:** **Fundamentacao** para o compromisso seletividade x
robustez de `sigma` e para usar erro/subestimacao de cabeca como perturbacao
realista. PDF:
`complementary_search/On the Interaction of Head and Gaze Control With Acoustic Beam Width of a Simulated Beamformer in a Two-Talker Scenario.pdf`.

## 2020

### Corey e Singer - *Binaural Audio Source Remixing with Microphone Array Listening Devices*

**Pontos principais.** O artigo formula um filtro de remixagem que altera
independentemente o nivel desejado de cada fonte, em vez de isolar apenas um
alvo. O projeto equilibra realce, distorcao espectral e preservacao de pistas
interaurais. Simulacoes com arranjos de diferentes tamanhos mostram que mais
graus de liberdade permitem maior controle com menor distorcao.

**Relacao com o nosso trabalho.** E o antecedente tecnico mais direto da ideia de
ganho por fonte. Nosso estudo complementa essa formulacao ao perguntar como um
controle orientado pela cabeca se comporta quando os objetos sao produzidos por
separadores imperfeitos e atrasados.

**Pontos fortes.** Trata explicitamente o compromisso entre manipulacao e
transparencia binaural. Rejeita a dicotomia simplista entre mistura intacta e
fonte totalmente isolada.

**Pontos fracos para o nosso objetivo.** A avaliacao e baseada no filtro de
arranjo e em fontes/direcoes modeladas, nao na saida de separadores reais. Nao ha
politica de intencao, movimento da cabeca, corpus amplo de fala ou avaliacao de
atraso de estimativa.

**Uso recomendado:** citacao obrigatoria e principal trabalho relacionado a
remixagem. PDF:
`papers/Binaural_Audio_Source_Remixing_with_Microphone_Array_Listening_Devices.pdf`.

### Haas et al. - *Interactive Auditory Mediated Reality: Towards User-Defined Personal Soundscapes*

**Pontos principais.** Um estudo de amostragem de experiencias por uma semana
(`n=12`) e um estudo subsequente em VR (`n=12`) investigaram como usuarios
gostariam de alterar fontes cotidianas. Quatro estados, `muted`, `quieter`,
`louder` e `unchanged`, cobriram a maior parte das preferencias. O estado
"quieto, mas audivel" foi particularmente relevante.

**Relacao com o nosso trabalho.** Da suporte humano a preservacao da cena em vez
de uma selecao tudo-ou-nada. A nossa sobreposicao reforca o alvo sem exigir que o
restante do ambiente seja eliminado.

**Pontos fortes.** Parte de experiencias cotidianas e traduz os achados em
requisitos de interacao por fonte. Discute consciencia situacional e risco de
mutar informacao relevante.

**Pontos fracos para o nosso objetivo.** Avalia preferencias e interfaces, nao a
qualidade acustica de uma implementacao. A segunda etapa e simulada em VR e nao
testa separacao, latencia ou inteligibilidade.

**Uso recomendado:** motivacao de experiencia do usuario. PDF:
`papers/Interactive Auditory Mediated Reality Towards Userdefined Personal Soundscapes.pdf`.

### Mehra et al. - *Potential of Augmented Reality Platforms to Improve Individual Hearing Aids and to Support More Ecologically Valid Research*

**Pontos principais.** O artigo propoe que uma plataforma AR represente a cena
por objetos digitais produzidos por separacao de falantes, supressao de ruido e
realce. Esses objetos podem ser manipulados conforme a intencao do usuario e
entregues a aparelhos auditivos, que permanecem responsaveis pela compensacao
da perda. A plataforma tambem serviria como instrumento de pesquisa
ecologicamente valida.

**Relacao com o nosso trabalho.** E a base conceitual central. O benchmark
operacionaliza uma parte especifica dessa visao: objetos de fala separados,
ganho determinado por orientacao e recomposicao sobre a cena original.

**Pontos fortes.** Conecta separacao, intencao, contexto, hardware AR e aparelhos
auditivos em uma arquitetura coerente. Delimita AR como frontend de realce, sem
confundi-lo com a compensacao audiologica.

**Pontos fracos para o nosso objetivo.** E um artigo de perspectiva. Nao define
uma politica de ganho, um contrato para o separador ou limites quantitativos de
latencia e vazamento; esses pontos sao justamente parte da nossa lacuna.

**Uso recomendado:** citacao obrigatoria para conceito, motivacao e arquitetura.
PDF:
`papers/Potential of Augmented Reality Platforms to Improve Individual Hearing Aids and to Support More Ecologically Valid Research.pdf`.

### Han, Luo e Mesgarani - *Real-Time Binaural Speech Separation with Preserved Spatial Cues*

**Pontos principais.** O trabalho estende TasNet para uma arquitetura MIMO que
recebe mistura binaural e produz as duas orelhas de cada falante separado. O
modelo preserva ITD e ILD sem uma etapa posterior de reposicionamento. Em
reverberacao moderada, o artigo reporta, em media, 9,4 dB de melhora de SNR, erro
de ITD de 5,9 microssegundos e erro de ILD de 0,23 dB.

**Relacao com o nosso trabalho.** E um forte candidato conceitual para `PROC-X`:
produz os objetos binaurais que o controlador precisa e fornece diagnosticos de
erro espacial diretamente relevantes.

**Pontos fortes.** Saida binaural por fonte, baixa latencia em relacao a metodos
por STFT e avaliacao conjunta de separacao e pistas espaciais.

**Pontos fracos para o nosso objetivo.** A avaliacao e predominantemente
sintetica, com numero e configuracao de falantes controlados. O artigo nao testa
remixagem sobre a cena original, politica angular de ganho ou uma superficie
conjunta de atraso e vazamento.

**Uso recomendado:** metodo relacionado e possivel comparador neural. PDF:
`papers/Real-Time_Binaural_Speech_Separation_with_Preserved_Spatial_Cues.pdf`.

### Geirnaert, Francart, Bertrand - *An Interpretable Performance Metric for Auditory Attention Decoding Algorithms in a Context of Neuro-Steered Gain Control*

**Pontos principais.** (IEEE TNSRE 28(1):307-317.) Propoe a MESD (minimal
expected switch duration). O ganho relativo atendido/nao atendido e modelado por
uma cadeia de Markov de N estados uniformes em [0, 1]; cada decisao do AAD (com
acuracia p e janela tau) sobe ou desce um estado. Com restricoes de estabilidade
(P0 = 0,8 do tempo acima de um nivel de conforto c = 0,65) obtem-se o numero
minimo de estados e o tempo esperado de troca; a MESD e o minimo sobre tau.
O nivel de conforto e derivado de valores de SRT (11,2 dB) e de saturacao
(5 dB). Dados: 16 normo-ouvintes, dois falantes, envelopes limpos (sem
separacao). Toolbox publica (`exporl/mesd-toolbox`).

**Relacao com o nosso trabalho.** E o precedente formal de "erro do sinal de
controle -> figura de merito do sistema de ganho" e de limiares de tolerancia
ancorados em grandezas psicoacusticas. A nossa superficie de atraso x vazamento
e um analogo no dominio acustico; a derivacao de c a partir de SRT e um modelo
de como justificar os limiares de `ORACLE-TL`.

**Pontos fortes.** Modelo fechado, interpretavel e reprodutivel; separa
acuracia e latencia; codigo publico.

**Pontos fracos para o nosso objetivo.** O ganho e abstrato: nenhum audio e
renderizado; dois falantes; supoe envelopes limpos e decisoes independentes; sem
geometria, sem separador, sem vazamento, sem pistas espaciais.

**Uso recomendado:** **Metodo relacionado**; citar ao justificar limiares e a
ideia de mapear erro de controle em desempenho. PDF:
`complementary_search/An_Interpretable_Performance_Metric_for_Auditory_Attention_Decoding_Algorithms_in_a_Context_of_Neuro-Steered_Gain_Control.pdf`.

### Aroudi, Doclo - *Cognitive-Driven Binaural Beamforming Using EEG-Based Auditory Attention Decoding*

**Pontos principais.** (IEEE/ACM TASLP 28:862-875.) Cadeia completa: estimativa
de DOA (SVM/GCC-PHAT), RTFs (prototipo anecoico a partir do DOA ou estimadas),
beamformers MVDR/LCMV para gerar referencias, AAD por minimos quadrados em
ensaios de 30 s e beamformer binaural (BMVDR ou BLCMV) dirigido ao falante
decodificado. No BLCMV, o falante nao atendido e mantido com fator de
interferencia delta (0; 0,1; 0,2) igual nos dois ouvidos para preservar a
impressao espacial. Dois falantes a +-45 graus, BRIRs de aparelho auditivo em
cabeca artificial, ruido difuso, condicoes anecoica e T60 ~ 0,5 s; 16
normo-ouvintes, em malha aberta (o EEG ouviu o microfone de referencia, nao a
saida). O desenho cruza explicitamente RTF, DOA e AAD oraculo vs estimados. DOA
estimado custa so 0,9-1,1 dB de SINR; RTF estimada custa 3,2-7 dB. Sistema
EDOA-EAAD com BLCMV: 8,3-8,7 dB (anecoico) e 3,4-3,6 dB (reverberante); beam
fixo frontal quase nao ajuda. Ensaios mal decodificados dao ganho negativo;
delta = 0,2 e mais robusto a erros de AAD; delta > 0 preserva ILD/ITD do falante
nao atendido. Latencia de processamento determinada pela STFT (64 ms).

**Relacao com o nosso trabalho.** E o texto mais proximo do argumento de cena
preservada e da decomposicao oraculo vs real. O delta funciona como o nosso piso
de ganho/cena preservada; o cruzamento oraculo/estimado e o analogo da passagem
`ORACLE-TL` -> `PROC-X`. O erro de RTF e, na pratica, um proxy de vazamento.

**Pontos fortes.** Decomposicao sistematica da contribuicao de cada componente;
metricas de SINR e de pistas binaurais; condicoes anecoica e reverberante;
mostra o custo de decisoes erradas.

**Pontos fracos para o nosso objetivo.** Beamformer, nao objetos separados
somados a cena; dois falantes fixos; delta fixo, nao politica geometrica
continua; decisoes a cada 30 s; atraso e vazamento nao sao varridos como
variaveis controladas; sem metrica de inteligibilidade.

**Uso recomendado:** **Metodo relacionado**, citacao obrigatoria. Posicionar
nosso trabalho como extensao para objetos separados, controle geometrico
continuo e varredura controlada de atraso x vazamento. PDF:
`complementary_search/Cognitive-Driven_Binaural_Beamforming_Using_EEG-Based_Auditory_Attention_Decoding.pdf`.

## 2021

### Han, Luo e Mesgarani - *Binaural Speech Separation of Moving Speakers with Preserved Spatial Cues*

**Pontos principais.** O trabalho amplia a separacao binaural para falantes que
se movem. Uma estrutura em dois estagios faz separacao e realce no nivel da
sentenca, usando contexto longo para rastrear implicitamente cada falante e
resolver permutacoes. Supera adaptacao em blocos mesmo quando esta recebe
rastreamento oracular.

**Relacao com o nosso trabalho.** Mostra que movimento altera o proprio problema
de separacao, nao apenas o ganho do controlador. Ajuda a interpretar diferencas
entre nosso oraculo com atraso e separadores reais em cenas dinamicas.

**Pontos fortes.** Considera movimento, reverberacao, identidade ao longo do
tempo e preservacao espacial em conjunto.

**Pontos fracos para o nosso objetivo.** O uso de contexto no nivel da sentenca
nao corresponde diretamente a um separador causal de baixa latencia. Os dados
sao majoritariamente simulados, ha degradacao quando fontes se aproximam e a
reverberacao continua sendo uma dificuldade reconhecida.

**Uso recomendado:** estado da arte dinamico e contraponto de causalidade. PDF:
`papers/Binaural Speech Separation of Moving Speakers With Preserved Spatial Cues.pdf`.

### Schuller - *Low Latency Time Domain Multichannel Speech and Music Source Separation*

**Pontos principais.** O artigo busca separacao multicanal "util", de baixa
complexidade e atraso inferior a aproximadamente 6 ms. Usa filtros de atraso
fracionario e atenuacao no dominio do tempo, cujos parametros sao atualizados em
paralelo por uma otimizacao sem gradiente chamada Random Directions.

**Relacao com o nosso trabalho.** E uma referencia importante para tratar
latencia como requisito de sistema e para justificar que a melhor qualidade
offline pode nao ser a melhor escolha para um dispositivo de escuta.

**Pontos fortes.** Objetivo de implementacao claro, processamento online e
avaliacao com fala, musica, mais microfones e configuracoes 3D.

**Pontos fracos para o nosso objetivo.** O modelo de mistura e simples e a
otimizacao estocastica produz desempenho variavel durante a convergencia. Nao
ha saida binaural com preservacao explicita de ITD/ILD, avaliacao perceptual ou
controle por fonte sobre uma cena preservada.

**Uso recomendado:** requisito de latencia e possivel familia estatistica. PDF:
`papers/Low_Latency_Time_Domain_Multichannel_Speech_and_Music_Source_Separation-2.pdf`.

### Moustakas et al. - *Prediction and Controlling of Auditory Perception in Augmented Environments*

**Pontos principais.** O artigo substitui ganhos fixos de mistura AAR por um
modelo dinamico baseado em predicao de loudness binaural. Um banco de filtros em
sete bandas ajusta o componente virtual em funcao da energia do ambiente real.
Testes objetivos e subjetivos indicam preferencia pelo mix adaptativo.

**Relacao com o nosso trabalho.** Demonstra outra politica para controlar o ganho
de um componente adicionado a cena. E util para distinguir nosso controle
geometrico, por fonte, de um controle perceptual agregado por loudness.

**Pontos fortes.** Inclui calibracao, processamento em tempo real e avaliacao
subjetiva da mistura final.

**Pontos fracos para o nosso objetivo.** Opera sobre componentes real e virtual
agregados, nao sobre estimativas independentes de falantes. Varios limiares sao
ajustados empiricamente e o estudo nao examina separadores, movimento ou pistas
de intencao.

**Uso recomendado:** contexto de politicas adaptativas de mistura. PDF:
`papers/Prediction and Controlling of Auditory Perception in Augmented Environment A Loudness Based Dynamic Mixing Technique.pdf`.

## 2022

### Guiraud et al. - *An Introduction to the Speech Enhancement for Augmented Reality (SPEAR) Challenge*

**Pontos principais.** O SPEAR transforma dados egocentricos do EasyCom em um
benchmark de realce para AR. Combina gravacoes reais, cenas simuladas,
movimentos de cabeca e metadados de pose. O artigo discute como alinhar
referencias de microfone proximo para metricas intrusivas e remove trechos de
voz propria das comparacoes.

**Relacao com o nosso trabalho.** E o precedente metodologico mais proximo para
avaliar algoritmos com geometria e movimento conhecidos, mantendo separados os
casos real e simulado. Reforca a necessidade de declarar o que e conhecido pelo
algoritmo e o que existe apenas para avaliacao.

**Pontos fortes.** Dados realistas, pose egocentrica, multiplos microfones e
avaliacao comunitaria reproduzivel.

**Pontos fracos para o nosso objetivo.** O EasyCom original tem menos de 7% de
sobreposicao de fala e referencias proximas ruidosas. O desafio avalia realce de
um alvo, nao objetos separados e remixados com ganhos independentes.

**Uso recomendado:** desenho de benchmark e discussao de validade. PDF:
`papers/An_Introduction_to_the_Speech_Enhancement_for_Augmented_Reality_Spear_Challenge.pdf`.

### Yang, Barde e Billinghurst - *Audio Augmented Reality: A Systematic Review of Technologies, Applications, and Future Research Directions*

**Pontos principais.** A revisao parte de 563 publicacoes e analisa 117 em maior
detalhe. Organiza AAR em rastreamento de pose, modelagem de acustica, sintese
espacial, interacao e display, alem de sete dominios de aplicacao. Mostra que
modelagem de sala e frequentemente omitida ou pouco documentada.

**Relacao com o nosso trabalho.** Oferece a visao panoramica e ajuda a justificar
o uso de respostas medidas em vez de tratar acustica como detalhe. Tambem
permite situar nosso sistema como AAR de modificacao auditiva, embora a definicao
dos autores enfatize sons virtuais sintetizados.

**Pontos fortes.** Busca sistematica ampla, taxonomia tecnologica e identificacao
de lacunas de implementacao.

**Pontos fracos para o nosso objetivo.** A cobertura vai apenas ate novembro de
2021 e e dominada por renderizacao de sons virtuais. Separacao, objetos derivados
da cena e requisitos de dispositivos auditivos nao sao o eixo central.

**Uso recomendado:** revisao geral e terminologia, nao evidência de desempenho.
PDF:
`papers/Audio Augmented Reality A Systematic Review of Technologies, Applications, and Future Research Directions.pdf`.

### Gupta et al. - *Augmented/Mixed Reality Audio for Hearables: Sensing, Control, and Rendering*

**Pontos principais.** Esta revisao organiza sistemas de hearables em tres
blocos: sensoriamento, controle do som real e renderizacao virtual. Discute
arranjos de microfones, transparencia, cancelamento, estimacao do usuario e do
dispositivo, BRIRs dinamicas, plausibilidade e restricoes de tempo real.

**Relacao com o nosso trabalho.** Fornece a arquitetura de nivel superior para
explicar onde se encontram separador, controlador de atencao e renderizacao.
Tambem sustenta a necessidade de avaliar simultaneamente realce e preservacao de
pistas binaurais.

**Pontos fortes.** Revisao tecnica abrangente e orientada a sistemas vestiveis,
com ligacao clara entre processamento, psicoacustica e implementacao.

**Pontos fracos para o nosso objetivo.** Por ser uma revisao, nao testa um
pipeline integrado nem produz limites quantitativos para atraso ou vazamento.
A amplitude do escopo reduz a profundidade em separacao por objeto.

**Uso recomendado:** citacao obrigatoria para arquitetura e desafios praticos.
PDF:
`papers/Augmented_Mixed_Reality_Audio_for_Hearables_Sensing_control_and_rendering.pdf`.

### Xu e Choudhury - *Learning to Separate Voices by Spatial Regions*

**Pontos principais.** O artigo troca a separacao de um numero fixo de falantes
pela separacao de regioes angulares. Uma etapa de agrupamento espacial produz
exemplos relativamente limpos para treinamento auto-supervisionado de um modelo
personalizado ao HRTF do usuario. Cada saida pode conter mais de uma voz da
mesma regiao.

**Relacao com o nosso trabalho.** E diretamente relevante para a pergunta sobre
geometria e `sigma`: mostra que resolucao espacial, personalizacao e separacao
angular estao acopladas. Serve como comparador conceitual de uma politica por
campo angular.

**Pontos fortes.** Remove a exigencia de conhecer o numero de fontes, explora
HRTFs personalizados e identifica explicitamente os limites de ITD/ILD,
aliasing e fontes proximas.

**Pontos fracos para o nosso objetivo.** A unidade de saida e a regiao, nao o
falante. Fontes proximas se fundem, e as hipoteses usadas para gerar
pseudo-rotulos espaciais degradam com reverberacao e colisao tempo-frequencia.
Nao ha remixagem de objetos individuais ou politica de ganho continuo.

**Uso recomendado:** metodo relacionado essencial para controle geometrico.
PDF: `papers/Learning to Separate Voices by Spatial Regions.pdf`.

### Lu, Brimijoin - *Sound Source Selection Based on Head Movements in Natural Group Conversation*

**Pontos principais.** (Trends in Hearing 26, 2022; Meta Reality Labs.) Usa o
dataset publico EasyCom (conversas de 4 e 5 pessoas, ruido de 71 dB SPL,
Optitrack a 20 Hz). A orientacao da cabeca subestima o falante ativo com
inclinacao consistente com 0,6 (escala 1,6) dos estudos de laboratorio, mas o
intercepto varia com o arranjo dos falantes (provavelmente pela orientacao do
tronco). Os autores concluem que a cabeca sozinha nao basta para prever o local
do alvo. Um HMM com emissoes gaussianas (um estado por falante, posicoes
conhecidas) tem erro angular menor que a cabeca crua ou escalada e converge com
poucos minutos de dados. Observam que o comportamento muda quando o realce esta
ligado, e que o laco selecao-realce precisa ser estudado.

**Relacao com o nosso trabalho.** Fornece estatisticas realistas de erro da
cabeca em conversa natural (subestimacao e vies dependente de layout), que
podem parametrizar a perturbacao de orientacao no benchmark. Tambem justifica
manter as posicoes das fontes como conhecidas/registradas e usar a cabeca como
pista de controle, nao como verdade de atencao.

**Pontos fortes.** Dados naturais e publicos; separa inclinacao e intercepto;
compara selecao continua com classificacao discreta.

**Pontos fracos para o nosso objetivo.** Nenhum audio processado; avalia so
erro angular de selecao; anotacao de atencao manual e de um unico participante
por sessao; sem ganho, separacao ou cena.

**Uso recomendado:** **Contexto/Metodo relacionado** para modelar erro de
orientacao e para a ressalva de que orientacao nao e atencao. PDF:
`complementary_search/sound-source-selection-based-on-head-movements-in-natural-group-conversation.pdf`.

## 2023

### Higgins et al. - *Head Movement and Its Relation to Hearing*

**Pontos principais.** A revisao relaciona cinemática da cabeca, pistas
acusticas dinamicas, comportamento auditivo, mobilidade e dispositivos
assistivos. Mostra que movimento e orientacao dependem da tarefa, de instrucoes,
da disponibilidade visual e da audicao do usuario. Tambem resume beneficios
acusticos de orientacoes nao frontais em algumas geometrias.

**Relacao com o nosso trabalho.** E a melhor base para tratar orientacao como
pista comportamental e como variavel que muda a propria entrada binaural. Ao
mesmo tempo, obriga a evitar a frase simplista "orientacao e atencao".

**Pontos fortes.** Sintese interdisciplinar e ecologicamente informada. Liga
movimento voluntario, propriedades fisicas da cabeca e processamento de
dispositivos.

**Pontos fracos para o nosso objetivo.** Nao apresenta um controlador ou
separador e a literatura revisada e heterogenea. Os beneficios relatados nao
definem diretamente uma funcao gaussiana nem seu `sigma`.

**Uso recomendado:** citacao obrigatoria para orientacao e limites de inferencia
de intencao. PDF: `papers/Head movement and its relation to hearing.pdf`.

### Culling, D'Olne, Davies, Powell, Naylor - *Practical utility of a head-mounted gaze-directed beamforming system*

**Pontos principais.** (JASA 154(6):3760-3768.) Beamformer MVDR simulado a
partir de respostas de 8 microfones MEMS em oculos sobre manequim B&K, 48
alto-falantes. Filtros FIR pre-calculados por direcao de fonte x orientacao do
beam, trocados por quadro de video (25 fps) segundo um rastreador ocular. A
saida e **diotica** (mesmo sinal nos dois ouvidos), comparada com uma condicao
binaural sem beam. Atenuacao ponderada por fala de cerca de 6 dB a mais de 30
graus e ~10 dB nos extremos. Dois falantes-alvo a +-15 graus (conversa real) e
seis interferentes. Compreensao e inteligibilidade aproximadamente dobram com o
beam (ex.: 76,2% vs 39,0% de palavras). O olhar antecipa a troca de turno em 56%
dos casos e segue o falante dominante 85% do tempo nas duas condicoes.

**Relacao com o nosso trabalho.** Mostra que um sinal de intencao natural mais
beams derivados de um arranjo real produz grande beneficio. Mas descarta a cena
binaural (saida diotica), o oposto do nosso desenho de cena preservada. O perfil
de atenuacao (~6 dB a 30 graus) e um ponto de comparacao util para valores de
`sigma`.

**Pontos fortes.** Respostas de arranjo reais; conversa natural; desenho em duas
fases com audio e olhar reaproveitados; analise temporal de olhar e turnos.

**Pontos fracos para o nosso objetivo.** Saida diotica; dois falantes-alvo em
ritmo lento; latencia de controle nao varrida; sem separacao/objetos, sem
vazamento, sem metricas espaciais.

**Uso recomendado:** **Contexto**; citar como evidencia do beneficio de
direcionamento por intencao e como contraste quanto a preservacao da cena. PDF:
`complementary_search/Practical utility of a head-mounted gaze-directed beamforming system.pdf`.

## 2024

### Choudhari et al. - *Brain-Controlled Augmented Hearing for Spatially Moving Conversations in Multi-Talker Environments*

**Pontos principais.** O sistema combina separacao binaural independente de
falante, preservacao espacial e decodificacao de atencao por iEEG. Tres pacientes
acompanharam uma entre duas conversas que se moviam no plano frontal, com troca
de falantes e ruido de fundo. As trajetorias estimadas pelo separador auxiliam o
decodificador neural.

**Relacao com o nosso trabalho.** E uma demonstracao end-to-end de que separacao,
intencao e movimento devem ser avaliados como sistema. Nosso controlador usa uma
pista muito mais simples, mas pode ser estudado em uma grade geometrica e
computacional mais ampla.

**Pontos fortes.** Cenas dinamicas, conversacoes em vez de sentencas isoladas,
preservacao espacial e avaliacao objetiva e subjetiva.

**Pontos fracos para o nosso objetivo.** Apenas tres participantes e sinais
neurais invasivos. O sistema e especializado em um alvo atendido e nao fornece
uma caracterizacao geral de ganhos por objeto, atraso e vazamento. A escala
experimental limita generalizacao clinica.

**Uso recomendado:** estado da arte de sistema e contraponto de intencao. PDF:
`papers/Brain-Controlled Augmented Hearing for Spatially Moving Conversations.pdf`.

### Baligar et al. - *CATSE: A Context-Aware Framework for Causal Target Sound Extraction*

**Pontos principais.** O CATSE e uma familia causal de extratores de som alvo.
Uma variante recebe informacao oracular sobre as classes da mistura; outra usa,
apenas no treinamento, uma perda auxiliar de classificacao. Ambas superam um
Waveformer de tamanho e latencia comparaveis em extracao de uma ou varias
classes.

**Relacao com o nosso trabalho.** E relevante para a selecao de separadores
causais e para mostrar que o tipo de contexto disponivel deve fazer parte do
contrato experimental. Seu alvo por classe e diferente da nossa selecao
geometrica por fonte.

**Pontos fortes.** Restricao causal explicita, comparacao justa por tamanho e
latencia e suporte a multiplos alvos.

**Pontos fracos para o nosso objetivo.** A consulta identifica classes, nao
falantes individuais ou posicoes. A saida nao e concebida como par binaural por
objeto, e o artigo nao avalia preservacao de ITD/ILD nem recomposicao aditiva da
cena.

**Uso recomendado:** comparador de causalidade, nao substituto direto do
separador binaural. PDF:
`papers/CATSE A Context-Aware Framework for Causal Target Sound Extraction.pdf`.

### Bustoni, McGill e Brewster - *Exploring the Alteration and Masking of Everyday Noise Sounds Using Auditory Augmented Reality*

**Pontos principais.** Uma pesquisa online com 124 participantes compara seis
estrategias de AAR para 21 sons cotidianos. A preferencia depende da categoria e
da relevancia: sons relevantes tendem a ser preservados, enquanto reducao e
preferida para ruido irrelevante.

**Relacao com o nosso trabalho.** Reforca a justificativa para manter o ambiente
audivel e controlar fontes de modo seletivo, em vez de maximizar supressao de
forma indiscriminada.

**Pontos fortes.** Amostra maior que os estudos exploratorios anteriores e
analise explicita de relevancia do som.

**Pontos fracos para o nosso objetivo.** E uma pesquisa remota, dependente dos
dispositivos dos participantes, sem prototipo funcional. Nao avalia fala em
competicao, ganho por orientacao ou efeitos de separacao.

**Uso recomendado:** contexto de experiencia e seguranca. PDF:
`papers/Exploring the Alteration and Masking of Everyday Noise Sounds using Auditory Augmented Reality.pdf`.

### Xu et al. - *FoVNet: Configurable Field-of-View Speech Enhancement with Low Computation and Distortion for Smart Glasses*

**Pontos principais.** FoVNet realca todos os falantes dentro de um campo de
visao configuravel, sem exigir a direcao exata de cada alvo. Combina rede neural
de cerca de 50 MMACS, filtro de Wiener multicanal e pos-processamento. O treino
usa 40 mil salas simuladas, campos frontais variaveis e ate tres interferentes.

**Relacao com o nosso trabalho.** E o competidor conceitual mais proximo da
politica geometrica de `sigma`. Um FoV discreto e uma gaussiana continua
representam duas formas de converter geometria em prioridade auditiva.

**Pontos fortes.** Campo configuravel, baixo custo, generalizacao entre larguras
e avaliacao com arranjo de oculos.

**Pontos fracos para o nosso objetivo.** Produz uma mistura realcada do campo,
nao streams independentes por falante. Usa salas sinteticas a 16 kHz e limita o
FoV ao semiplano frontal. Nao permite aplicar posteriormente um ganho diferente
a cada fonte da mesma regiao.

**Uso recomendado:** comparador geometrico essencial. PDF:
`papers/FoVNet Configurable Field of View Speech Enhancement.pdf`.

### D'Olne et al. - *Group Conversations in Noisy Environments (GiN)*

**Pontos principais.** O GiN fornece mais de duas horas de conversacoes em grupo
com ruido de restaurante, tres salas, sete microfones proximos, microfones
binaurais, arranjo de cinco canais em oculos e pose de todos os participantes.
Um MVDR serve como baseline de realce.

**Relacao com o nosso trabalho.** E referencia para validacao futura fora da
sintese anecoica do MMHR-HRIR e para discutir a diferenca entre cenas
controladas, onde referencias sao exatas, e conversacoes reais.

**Pontos fortes.** Movimento natural, sobreposicao de fala, varios ambientes,
metadados espaciais e multiplas vistas de microfone.

**Pontos fracos para o nosso objetivo.** As referencias de microfone proximo tem
ruido e vazamento, o que limita metricas intrusivas. O volume de dados e a
diversidade de salas ainda sao modestos, e o dataset nao fornece objetos limpos
perfeitos para construir uma superficie oracular.

**Uso recomendado:** dataset de validacao ecologica ou trabalho futuro. PDF:
`papers/Group_Conversations_in_Noisy_Environments_GiN__Multimedia_Recordings_for_Location-Aware_Speech_Enhancement.pdf`.

### Veluri et al. - *Look Once to Hear: Target Speech Hearing with Noisy Examples*

**Pontos principais.** O usuario olha para um falante por alguns segundos para
capturar um exemplo binaural ruidoso. Uma rede extrai a identidade vocal e outra
rede causal mantem o realce mesmo depois que o usuario deixa de olhar. O sistema
embarcado processa blocos de 8 ms em 6,2 ms, com latencia total reportada de
18,24 ms, e foi avaliado em ambientes reais.

**Relacao com o nosso trabalho.** Mostra uma interface alternativa e muito forte
para transformar orientacao em intencao: a orientacao serve para matricular o
alvo, nao para atualizar continuamente seu ganho. O atraso reportado tambem e
uma referencia pratica para nossos requisitos.

**Pontos fortes.** Integracao completa, interface natural, causalidade, execucao
embarcada, generalizacao para falantes e ambientes nao vistos e estudos com
usuarios.

**Pontos fracos para o nosso objetivo.** Seleciona um unico falante e suprime o
restante, em vez de produzir objetos simultaneos remixaveis sobre a cena. O
controle passa a depender da identidade vocal e da matricula; nao testa uma
politica continua de ganho por geometria.

**Uso recomendado:** estado da arte em intencao natural e sistema causal. PDF:
`papers/Look Once to Hear Target Speech Hearing with Noisy Examples.pdf`.

### Dam et al. - *Taxonomy and Definition of Audio Augmented Reality: A Grounded Theory Study*

**Pontos principais.** Dados de workshop (`N=28`), grupos focais (`N=18`) e
entrevistas com especialistas (`N=6`) produzem uma definicao e uma taxonomia de
AAR com tres eixos: conexao com o ambiente, orientacao a objetivos e adaptacao
ao contexto. O artigo tambem propoe heuristicas para avaliar experiencias AAR.

**Relacao com o nosso trabalho.** Ajuda a explicar que nosso sistema e conectado
ao ambiente, orientado ao objetivo de realcar uma fonte e adaptado continuamente
a orientacao. Complementa definicoes centradas apenas em adicionar som virtual.

**Pontos fortes.** Definicao empiricamente fundamentada e foco explicito em
objetivos, contexto e transformacao de sons do ambiente.

**Pontos fracos para o nosso objetivo.** E um estudo qualitativo, sujeito aos
vieses reconhecidos pelos autores. A taxonomia nao especifica modelo de sinal,
criterios de separacao ou metricas de fala.

**Uso recomendado:** definicao moderna de AAR e delimitacao conceitual. PDF:
`papers/Taxonomy and definition of audio augmented reality (AAR) A grounded theory study.pdf`.

### Heintz, Geirnaert, Van de Ryck, Francart, Bertrand - *Probabilistic Gain Control in a Multi-Speaker Setting Using EEG-Based Auditory Attention Decoding*

**Pontos principais.** (EUSIPCO 2024, pp. 892-896.) Lei de ganho por falante
para S falantes: cada ganho g_s em [0, 1] e atualizado por
delta_s = (p_s - 1/S)/N, onde p_s e a probabilidade posterior de atencao do
AAD e N controla velocidade vs estabilidade. Avaliacao **apenas sobre as
trajetorias de ganho**: estabilidade P0 (tempo acima de c = 0,65) e reatividade
MSD (mediana do tempo de troca). Trocas sao induzidas artificialmente. Com AAD
por minimos quadrados e janelas de 1 s: MSD de 19 s (dois falantes, KUL) e 13 s
(tres conversas). Compara-se com a cadeia de Markov de 2020 e com o modelo de
espaco de estados de Aroudi et al. 2021.

**Relacao com o nosso trabalho.** E a lei de ganho por falante mais proxima na
linha neuro-dirigida e generaliza para S fontes, como a nossa. Porem nao e
geometrica (integra probabilidades de AAD), nao renderiza audio e o atraso
emerge da lei em vez de ser injetado. Pre-empta menos do que o resumo sugeria.

**Pontos fortes.** Formulacao simples para qualquer S; compromisso explicito
estabilidade x reatividade; dados com tres conversas.

**Pontos fracos para o nosso objetivo.** Sem audio, sem metrica acustica, sem
separador, sem vazamento, sem espacializacao; ganho abstrato.

**Uso recomendado:** **Metodo relacionado**; citar como lei de ganho
probabilistica alternativa a nossa politica geometrica instantanea. Novo alvo de
rastreamento: Aroudi et al. 2021, *Algorithms* 14(10):287 ("closed-loop
cognitive-driven gain control"). PDF:
`complementary_search/Probabilistic_Gain_Control_in_a_Multi-Speaker_Setting_Using_EEG-Based_Auditory_Attention_Decoding.pdf`.

## 2025

### Hjortkjaer et al. - *Real-time control of a hearing instrument with EEG-based attention decoding*

**Pontos principais.** (J. Neural Eng. 22:016027; projeto COCOHA, sistema
concluido em 2018.) Sistema fechado: modulos sem fio de microfones (WHISPER)
fazem separacao por MVDR (~11 ms), AAD por CCA e SVM, e um ganho por fluxo
separado com diferenca maxima de 10 dB. Duas leis de ganho: mapeamento
instantaneo (Weibull modificada) e rastreador de estado guiado pela taxa de
informacao. Simulacoes mostram que o instantaneo e rapido mas erratico e o
rastreador e suave mas atrasado. Exp. I (3 normo + 3 perda): troca media em
4,7 s; Exp. II (20 normo, AV vs so audio): 12,6 s com rastreador; sem diferenca
entre malha aberta e fechada. Erros de classificacao foram percebidos como
"altamente perturbadores". Nos experimentos as fontes eram limpas
(pre-gravadas); a re-espacializacao e o vazamento entre fluxos sao apenas
discutidos.

**Relacao com o nosso trabalho.** Confirma que "ganho por fluxo separado
controlado por intencao" e a arquitetura pretendida pela area e documenta a
baixa tolerancia a erros de controle. O contraste instantaneo vs integrado e
diretamente analogo a nossa politica gaussiana instantanea.

**Pontos fortes.** Sistema real ponta a ponta; participantes com perda
auditiva; leis de ganho comparadas; relato subjetivo.

**Pontos fracos para o nosso objetivo.** Prova de conceito sem avaliacao
quantitativa de audio; fontes limpas nos testes; latencia de decisao de
segundos; sem varredura controlada de atraso/vazamento; espacializacao nao
tratada; controle nao geometrico.

**Uso recomendado:** **Fundamentacao/Contexto**; citar para a arquitetura de
ganho por fluxo e para a sensibilidade a erros. PDF:
`complementary_search/Real-time control of a hearing instrument with EEG-based attention decoding.pdf`.

### Anwary et al. - *Gaze-Guided Auditory Focus: A Framework for Eye/Pose-Driven Noise Resistant Speech Enhancement*

**Pontos principais.** (BICS 2025, LNAI 16568:110-121, Springer 2027.)
Propoe separar fontes com microfones (ICA/NMF, reconhecimento de falante) e
selecionar o alvo como a fonte mais proxima do angulo de olhar/cabeca estimado
por camera (landmarks, solvePnP, iris). **So a estimativa do angulo de foco e
avaliada** (99,55-99,88% de acuracia vs alvos em 0, +-15, +-30, +-45 graus) e
distribuicoes de tempo de foco em sete cenarios de grupo. Nao ha resultados de
separacao ou realce; essa etapa e declarada trabalho futuro.

**Relacao com o nosso trabalho.** Descreve a mesma arquitetura em alto nivel
(separar e selecionar pela direcao), mas com selecao discreta e sem evidencia
acustica. Pre-empcao fraca.

**Pontos fortes.** Sensoriamento por camera barato; cenarios com cinco pessoas.

**Pontos fracos para o nosso objetivo.** Nenhum audio avaliado; secao de
separacao generica; acuracias referem-se a angulo, nao a sinal.

**Uso recomendado:** **Contexto**, citar apenas como precedente arquitetural.
PDF:
`complementary_search/Gaze-Guided Auditory Focus A Framework for EyePoseDriven Noise Resistant Speech Enhancement.pdf`.

## 2026

### Laichatkul et al. - *Auditory-Inspired Transformer for Binaural Speech Enhancement and Spatial Cue Preservation*

**Pontos principais.** BinauralViT combina representacoes de espectro, IPD e ILD
em um transformer inspirado em processamento auditivo. O teste usa fala de 58
falantes, HRIRs entre -90 e 90 graus em passos de 10 graus e ruidos nao vistos.
Obteve PESQ 2,78, SI-SNR 17,43 e menores erros de IPD/ILD que os baselines; o
MBSTOI ficou proximo de 0,98 para todos, evidenciando efeito teto.

**Relacao com o nosso trabalho.** E um candidato de estado da arte para os
diagnosticos de qualidade e preservacao espacial. Tambem mostra por que MBSTOI
deve ser interpretado com cuidado quando as condicoes ja sao faceis.

**Pontos fortes.** Avalia qualidade, inteligibilidade, supressao e pistas
binaurais com ruidos nao vistos, incluindo ablacões das pistas espaciais.

**Pontos fracos para o nosso objetivo.** A cena e sintetica, horizontal e de um
alvo realcado; nao ha evidencia de causalidade ou latencia embarcada. O efeito
teto de MBSTOI impede distinguir claramente os modelos em inteligibilidade, e a
saida nao oferece varios objetos controlaveis.

**Uso recomendado:** comparador recente e alerta metodologico sobre metricas.
PDF:
`papers/Auditory-Inspired_Transformer_for_Binaural_Speech_Enhancement_and_Spatial_Cue_Preservation.pdf`.

### Oh et al. - *Fine-Grained Soundscape Control for Augmented Hearing*

**Pontos principais.** Aurchestra detecta classes ativas, permite que o usuario
escolha ate cinco e gera um stream separado por classe para controle de volume.
O extrator opera em blocos de 6 ms e o projeto de janela reporta latencia
algoritmica de 10 ms. O sistema foi treinado para 20 classes, avaliado em cenas
sinteticas e ambientes reais e acompanhado por estudos de escuta e de interface.

**Relacao com o nosso trabalho.** E o trabalho que mais restringe nossa alegacao
de novidade: controle fino e simultaneo de varios componentes ja foi
demonstrado. A diferenca defensavel e que Aurchestra controla classes, enquanto
nosso benchmark estuda falantes individuais, geometria, ganho por orientacao e
um envelope quantitativo de erros do separador.

**Pontos fortes.** Multiplas saidas, controle independente, causalidade,
otimizacao embarcada e avaliacao em campo. Integra deteccao, interface,
extracao e remixagem em um unico sistema.

**Pontos fracos para o nosso objetivo.** O vocabulario e limitado a 20 classes e
nao distingue dois falantes da mesma classe. O treino binaural usa CIPIC
sintetico e o detector de eventos trabalha com janelas de segundos, muito mais
lentas que o extrator. Os proprios autores identificam controle no nivel de
falante como problema aberto.

**Uso recomendado:** citacao obrigatoria como estado da arte e delimitador de
novidade. PDF:
`papers/Fine-grained Soundscape Control for Augmented Hearing.pdf`.

### Schiavon, Bermudez, Costa - *Impact of auditory attention decoding accuracy on noise reduction systems for hearing aids*

**Pontos principais.** (Biomed. Signal Process. Control 113:109162; UFSC/IFSul.)
Dois filtros MWF (um por falante) e um decodificador CNN de lado de atencao
(EEG de 64 canais, KU Leuven, 16 sujeitos). Beamformers e VAD ideais (limite
superior), cena anecoica, falantes a +-90 graus, SIR 0/5 dB. A saida e o canal
MWF selecionado (**chave binaria**, sem transicao suave), monaural. Latencia de
decisao igual a meia janela (0,5-4 s). Ajustam-se curvas acuracia -> PESQ e
STOI e derivam-se acuracias minimas para limiares (PESQ 2,0; STOI 0,62): com
janela de 1 s e SIR 0, 82,6% (PESQ) e 64,8% (STOI), contra acuracia media
obtida de ~70%. Uma analise de sensibilidade com supressao de 10 dB e VAD real
eleva os limiares em 0,7-3,2 pontos.

**Relacao com o nosso trabalho.** E o trabalho mais recente de "requisitos":
traduz acuracia e latencia do controle em qualidade objetiva com limiares.
Difere de nos por usar selecao binaria, separacao quase ideal, nenhuma
varredura de vazamento, nenhuma geometria nem saida binaural.

**Pontos fortes.** Quantifica requisitos com limiares explicitos; relata taxas
de troca e duracao de trocas falsas; analise de sensibilidade a separacao nao
ideal.

**Pontos fracos para o nosso objetivo.** Beamformer/VAD ideais; dois falantes
fixos; anecoico; saida monaural; so PESQ/STOI; vazamento tratado em um unico
ponto (10 dB), nao como eixo.

**Uso recomendado:** **Metodo relacionado**, citacao obrigatoria como
precedente de mapeamento de requisitos; nosso eixo de vazamento e a politica
geometrica continua com cena preservada sao a diferenca. PDF:
`complementary_search/Impact of auditory attention decoding accuracy on noise reduction systems for hearing aids.pdf`.

## Sintese critica

### Buscas e selecao

A revisao combina as duas consultas descritas em `SCREENING.md`. Depois da
deduplicacao, 412 registros unicos foram triados por titulo e resumo (342 da
Consulta 1 e 70 da Consulta 2); 33 foram retidos como evidencia central e 21
como apoio. Os 37 textos lidos aqui sao os 24 de Prioridade A e os de Prioridade B
e C usados para fechar lacunas. A conclusao sobre novidade e sempre
"nao identificado no conjunto revisado", nunca prova de inexistencia.

A leitura integral corrigiu alguns papeis atribuidos no screening: Heintz 2024
e Gaze-Guided Auditory Focus nao trazem resultados de audio; Grimm e de 2018
(indexado como 2020) e usa realce idealizado; Schiavon 2026 usa beamformer e
VAD ideais com chave binaria monaural; Culling 2023 entrega saida diotica; e
Hjortkjaer 2025 usa fontes limpas nos experimentos.

### Evolucao observada

A literatura progride em duas linhas que pouco se citam. Na linha de AAR,
primeiro AAR significava principalmente adicionar som virtual coerente ao
ambiente real. Depois passou a incluir modificacao da cena e personalizacao por
contexto. Em seguida, separacao binaural e remixagem tornaram possivel tratar
componentes da cena como objetos. Por fim, sistemas recentes passaram a combinar
interfaces de intencao, redes causais, hardware embarcado e controle de uma ou
varias classes.

Na linha de aparelhos auditivos dirigidos pelo ouvinte, olhar, cabeca e EEG
passaram de sinais de selecao com realce idealizado (Grimm; Hladek) para
controladores modelados formalmente (Geirnaert; Heintz), beamformers binaurais
com componentes oraculo e estimados (Aroudi e Doclo), sistemas fechados com
separacao real (Hjortkjaer) e mapas de requisitos de acuracia e latencia
(Schiavon).

Essa evolucao muda o argumento do artigo. A contribuicao nao pode ser apresentada
como a primeira AAR controlavel, a primeira separacao binaural, a primeira
remixagem independente, o primeiro uso de cabeca/olhar/atencao para dirigir um
aparelho, o primeiro controle de ganho por falante a partir de um sinal
imperfeito nem o primeiro mapeamento de requisitos de controle. Corey e Singer,
Han et al., Xu et al., FoVNet, Look Once to Hear, Aurchestra, Grimm, Hladek,
Aroudi e Doclo, Geirnaert, Heintz e Schiavon impedem essas formulacoes.

### Lacuna que permanece

Os componentes ja foram demonstrados e varios sistemas os combinaram como prova
de conceito: Aroudi e Doclo juntam controle por atencao e saida binaural que
preserva parte da cena; Hjortkjaer junta separacao real e ganho por fluxo em
malha fechada; Grimm junta olhar e cabeca com ganho por fonte; Look Once to Hear
e Aurchestra juntam interface de intencao, separacao e remixagem em tempo real.
Afirmar que "ninguem integra essas partes" nao e defensavel.

O que nao foi encontrado nos textos lidos e uma **caracterizacao sistematica de
requisitos** dessa integracao, combinando em um mesmo contrato experimental:

1. uma cena binaural preservada e reforco aditivo por estimativas de falantes
   (Aroudi e Doclo se aproximam pelo fator delta do BLCMV; Culling e Schiavon
   descartam a cena);
2. ganho escalar **continuo** por fonte definido por uma funcao **projetada** do
   angulo cabeca-fonte (as gaussianas de Grimm modelam incerteza de DOA; Hladek
   usa duas larguras de beam fixas);
3. variacao conjunta da separacao e da posicao absoluta das fontes;
4. derivacao de uma politica simples `sigma*(separacao)` em validacao e teste em
   HATS, canais de microfone e separadores diferentes;
5. uma superficie oracular de atraso e vazamento, com ambos como eixos
   controlados, seguida do posicionamento de separadores reais nessa superficie
   (Geirnaert e Schiavon modelam acuracia e latencia do controle, nao o
   vazamento da separacao; em Aroudi e Doclo o erro de RTF e apenas um proxy);
6. diagnosticos que separem atraso, vazamento, supressao do alvo, distorcao e
   erro de pistas espaciais.

Formulacao sugerida para o manuscrito:

> "Prior work has demonstrated the individual components of attention-driven
> augmented hearing, including attention models based on gaze, EEG or head
> orientation, per-source gain control, and binaural source separation with
> spatial preservation, and several systems have combined them as proofs of
> concept. However, in the reviewed literature we did not identify a systematic
> characterization of how such a system should be parameterized and how much
> control and separation error it tolerates when separated talkers are
> reinforced over a preserved binaural scene."

Essa e a formulacao de lacuna mais defensavel. Ela descreve uma contribuicao de
**caracterizacao de sistema e requisitos**, e nao a invencao isolada de um novo
separador, de uma nova modalidade de AAR ou de um novo sinal de controle.

### Matriz de comparacao

Atraso e vazamento significam variacao **controlada como fator experimental**.

| Trabalho | Cena preservada + reforco | Objetos por falante | Controle geometrico continuo | Atraso | Vazamento | Separadores reais | Avaliacao em audio |
|---|---|---|---|---|---|---|---|
| Corey e Singer 2020 | Sim (remix) | Parcial | Nao | Nao | Nao | Nao (filtro linear) | Sim |
| Han et al. 2020/2021 | Parcial | Sim | Nao | Nao | Nao | Sim | Sim |
| FoVNet 2024 | Nao | Nao (regiao) | Sim (campo de visao) | Nao | Nao | Sim | Sim |
| Aurchestra 2026 | Sim (por classe) | Nao (classes) | Nao | Nao | Nao | Sim | Sim |
| Grimm 2018 | Nao avaliada | Sim (ideal) | Parcial (gaussiana de DOA no olhar) | Integracao fixa de 1 s | Nao | Nao | SNR ideal |
| Hladek 2019 | Sim (anel de caixas) | Ideal (fonte conhecida) | Parcial (beam, 2 larguras) | ~32 ms fixo | Nao | Nao | Inteligibilidade normalizada |
| Geirnaert 2020 | Nao | Ganho relativo abstrato | Nao (AAD) | Modelado (janela) | Nao | Nao | Nao |
| Aroudi e Doclo 2020 | Parcial (delta, ILD/ITD) | Beamformer por falante | Nao (AAD + DOA) | 30 s de decisao; STFT 64 ms | Proxy via RTF estimada | Componentes estimados | SINR + ILD/ITD |
| Lu e Brimijoin 2022 | Nao | Nao | Cabeca/HMM (so selecao) | Nao | Nao | Nao | Nao |
| Culling 2023 | Nao (diotico) | Nao (beam) | Parcial (olhar -> beam) | Quadro de 40 ms, nao varrido | Nao | Beam de arranjo real | Inteligibilidade |
| Heintz 2024 | Nao | Ganho abstrato por S | Nao (AAD) | Emergente (MSD) | Nao | Nao | Nao |
| Hjortkjaer 2025 | Nao tratada | Sim (fluxos) | Nao (AAD) | Segundos, emergente | Discutido | MVDR (nao nos testes) | Subjetiva |
| Anwary 2025 | Nao | Proposto | Olhar/cabeca, argmin | Nao | Nao | Nao | Nao |
| Schiavon 2026 | Nao (monaural) | MWF por falante (ideal) | Nao (AAD de lado) | Meia janela | Um ponto (10 dB) | Nao | PESQ/STOI |
| **Este trabalho** | **Sim (binaural)** | **Sim** | **Gaussiana continua (`sigma`)** | **Varrido** | **Varrido** | **Sim (PROC-X)** | **Multimetrica + ITD/ILD** |

### Pontos que o desenho experimental deve absorver

- **Posicao absoluta e separacao nao podem ser confundidas.** Giuliani e Brayda,
  a separacao por regioes e o FoVNet mostram que desempenho varia com a geometria
  completa.
- **Orientacao e uma pista de controle, nao uma verdade de atencao.** Korzepa,
  Higgins, Look Once to Hear e Lu e Brimijoin deixam claro que intencao depende
  da tarefa, da interface e do arranjo dos falantes.
- **Distinguir `sigma` das gaussianas de Grimm.** Declarar que `sigma` e
  largura de politica, escolhida pela geometria, e nao incerteza de DOA.
- **Tratar `sigma` como compromisso seletividade x robustez.** Hladek mostra
  empiricamente esse compromisso; o benchmark deve reporta-lo explicitamente
  (supressao vs perda com erro ou troca de alvo).
- **Usar erros de orientacao realistas.** A subestimacao da cabeca (inclinacao
  ~0,6) e o vies dependente do arranjo (Lu e Brimijoin; Hladek) sao boas
  perturbacoes alem do jitter gaussiano.
- **Preservacao espacial precisa de metricas proprias.** Han et al., Corey e
  Singer, BinauralViT e Aroudi e Doclo justificam medir erros de ITD/ILD alem de
  SI-SDR.
- **MBSTOI nao deve ser a unica evidencia.** O efeito teto observado em
  BinauralViT e as referencias imperfeitas de SPEAR/GiN mostram que uma metrica
  isolada pode ocultar diferencas relevantes.
- **Latencia deve ser medida, nao apenas declarada pelo tamanho do bloco.**
  Schuller, CATSE, Look Once to Hear e Aurchestra distinguem atraso algoritmico,
  tempo de inferencia e resposta da interface.
- **Oraculos e separadores reais respondem perguntas diferentes.** A superficie
  `ORACLE-TL` caracteriza tolerancia do pipeline; `PROC-X` adiciona supressao,
  distorcao, permutacao e erro espacial. Aroudi e Doclo e o precedente
  metodologico mais citavel para essa decomposicao.
- **Ancorar limiares em grandezas interpretaveis.** Geirnaert (conforto via SRT)
  e Schiavon (PESQ 2,0; STOI 0,62) mostram como definir tolerancias.
- **Relatar o custo de ganho errado.** Aroudi e Doclo (ganho negativo em ensaios
  mal decodificados) e Hjortkjaer (erros "perturbadores") justificam medir a
  supressao do alvo quando o controle erra.
- **Discutir lei instantanea vs integrada.** A gaussiana instantanea fica no
  extremo rapido do compromisso descrito por Hjortkjaer, Heintz e Geirnaert;
  isso deve ser dito, inclusive como limitacao.
- **A saida precisa ser definida.** FoVNet entrega uma mistura por regiao;
  Aurchestra entrega streams por classe; Han et al. entrega pares binaurais por
  falante. Apenas a ultima forma corresponde diretamente ao objeto exigido pelo
  nosso controlador.

### Conjunto minimo de referencias para o nucleo do manuscrito

Para uma introducao e related work compactos, as referencias de maior retorno
sao:

1. Harma et al. (2004): definicao historica de AAR real mais virtual.
2. Mehra et al. (2020): objetos digitais, intencao e aparelhos auditivos.
3. Corey e Singer (2020): remixagem independente e transparencia binaural.
4. Han et al. (2020; 2021): separacao binaural e movimento com pistas espaciais.
5. Gupta et al. (2022): arquitetura de sensing-control-rendering para hearables.
6. Xu e Choudhury (2022) e FoVNet (2024): controle por regiao e geometria.
7. Higgins et al. (2023): significado e limites do movimento da cabeca.
8. Look Once to Hear (2024): selecao natural e implementacao causal.
9. Aurchestra (2026): controle fino de multiplas classes e limite atual da
   alegacao de novidade.
10. Grimm et al. (2018): ponderacao gaussiana por azimute a partir do olhar.
11. Hladek et al. (2019): compromisso largura do beam x erro de orientacao.
12. Aroudi e Doclo (2020): controle por atencao com componentes oraculo e
    estimados e preservacao parcial de pistas binaurais.
13. Geirnaert et al. (2020) e Schiavon et al. (2026): requisitos de acuracia e
    latencia do controle.

SPEAR e GiN devem aparecer na metodologia ou discussao de datasets. CATSE,
BinauralViT e Schuller sustentam as decisoes de causalidade, latencia e metricas.
Heintz (2024), Hjortkjaer (2025), Culling (2023) e Lu e Brimijoin (2022) entram
na discussao de leis de ganho, sistemas fechados e erros de orientacao;
Gaze-Guided Auditory Focus, apenas como precedente arquitetural. Os trabalhos de
taxonomia e experiencia do usuario podem ser citados de forma mais economica
para definir AAR e justificar a preservacao da cena.

### Rastreamento de citacoes pendente

Rastreamento separado das bases e nao somado a contabilidade do screening:

1. Heintz et al. 2024 e Aroudi et al. 2021, *Algorithms* 14(10):287 (controle de
   ganho cognitivo em malha fechada): para frente.
2. Schiavon et al. 2026: para tras e para frente.
3. Geirnaert et al. 2020 e a revisao de 2021 na IEEE Signal Processing Magazine:
   para frente, filtrando por "gain control", "switch" e "latency".
4. Grimm et al. 2018 e Hendrikse et al. 2018-2020 (linha de Oldenburg sobre
   cabeca e olhar): para frente.
5. Corey e Singer 2020, Han et al., FoVNet e Aurchestra: para tras e para
   frente.
6. Hladek et al. 2019, Lu e Brimijoin 2022, Best et al. 2017, Roverud et al.
   2018, Favre-Felix et al. 2018 e Brimijoin et al. 2010: para frente.
7. Itens conhecidos que nenhuma consulta retornou: Chen et al. 2024 (*sound
   bubbles*), Mohapatra et al. 2026, Tesch e Gerkmann 2022/2023, He et al. 2026
   (*CoHear*) e Papavasileiou et al. 2024.

## Resumo executivo

O conjunto revisado confirma que a ideia geral do sistema e cientificamente
plausivel e bem ancorada: AAR pode sobrepor conteudo controlado a cena real;
fontes ou classes podem ser separadas e remixadas; orientacao, olhar, contexto ou
sinais neurais podem expressar intencao e dirigir ganhos por fonte; e saidas
binaurais podem preservar pistas espaciais. A literatura ja demonstra essas
partes e algumas combinacoes delas: Aurchestra controla varias classes em tempo
real, Grimm pondera fontes por uma gaussiana no azimute do olhar, Hladek mede o
compromisso entre largura do beam e erro de orientacao, Aroudi e Doclo decompoem
um sistema guiado por atencao em componentes oraculo e estimados, e Geirnaert e
Schiavon traduzem acuracia e latencia do controle em requisitos.

Nenhum dos textos lidos, porem, avalia em audio uma politica geometrica continua
sobre objetos separados somados a uma cena binaural preservada, com atraso e
vazamento varridos como eixos e separadores reais posicionados na superficie
resultante. O valor novo do estudo JAES deve ser essa ponte quantitativa: em
quais geometrias uma politica gaussiana simples e estavel, quanto atraso e
vazamento o reforco tolera, como essas tolerancias mudam entre HATS e
configuracoes de microfone e onde separadores reais caem em relacao ao oraculo.
Esse enquadramento e mais preciso, menos vulneravel a precedentes e mais util
para projetar um sistema implementavel.
