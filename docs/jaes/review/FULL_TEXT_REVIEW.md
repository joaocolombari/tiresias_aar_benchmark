# Revisao cronologica da literatura selecionada

## Escopo e criterio de leitura

Este documento registra a leitura dos 27 textos completos selecionados no
screening. A revisao foi orientada pelo estudo JAES planejado neste repositorio:
um benchmark computacional de reforco auditivo guiado pela orientacao da cabeca,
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
| 2018-2019 | A area passa a discutir intencao, personalizacao, plausibilidade e diferentes significados de AAR. | Justifica o controle comportamental, mas alerta que orientacao nao equivale automaticamente a atencao. |
| 2020-2021 | Manipulacao por fonte, remixagem binaural e separacao com preservacao espacial tornam-se tecnicamente concretas. | Fornece a base mais direta para o modelo de reforco e para os diagnosticos de ITD/ILD. |
| 2022-2023 | Surgem revisoes abrangentes, benchmarks egocentricos, separacao por regiao e sinteses sobre movimento da cabeca. | Mostra a necessidade de avaliar geometria, movimento e dados realistas de forma conjunta. |
| 2024 | Sistemas causais, interfaces naturais, datasets realistas e controle por campo de visao aproximam a area do uso cotidiano. | Define comparadores e requisitos de latencia, mas em geral produz um alvo ou uma regiao, nao objetos de fala independentes. |
| 2026 | Modelos recentes enfatizam preservacao binaural e controle simultaneo de varias classes. | Limita alegacoes de pioneirismo; a novidade deve estar no envelope de requisitos e na politica geometrica, nao no controle independente em si. |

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

## Sintese critica

### Evolucao observada

A literatura progride em quatro etapas. Primeiro, AAR significava principalmente
adicionar som virtual coerente ao ambiente real. Depois, passou a incluir
modificacao da cena e personalizacao por contexto. Em seguida, separacao
binaural e remixagem tornaram possivel tratar componentes da cena como objetos.
Por fim, sistemas recentes passaram a combinar interfaces de intencao, redes
causais, hardware embarcado e controle de uma ou varias classes.

Essa evolucao muda o argumento do artigo. A contribuicao nao pode ser apresentada
como a primeira AAR controlavel, a primeira separacao binaural nem a primeira
remixagem independente. O conjunto de trabalhos de Corey e Singer, Han et al.,
Xu et al., FoVNet, Look Once to Hear e Aurchestra impede essas formulacoes.

### Lacuna que permanece

Nos textos lidos, nao foi encontrada uma avaliacao que combine, em um mesmo
contrato experimental:

1. uma cena binaural preservada e reforco aditivo por estimativas de falantes;
2. ganho escalar continuo por fonte definido pela orientacao da cabeca;
3. variacao conjunta da separacao e da posicao absoluta das fontes;
4. derivacao de uma politica simples `sigma*(separacao)` em validacao e teste em
   HATS, canais de microfone e separadores diferentes;
5. uma superficie oracular de atraso e vazamento seguida do posicionamento de
   separadores reais nessa superficie;
6. diagnosticos que separem atraso, vazamento, supressao do alvo, distorcao e
   erro de pistas espaciais.

Essa e a formulacao de lacuna mais defensavel. Ela descreve uma contribuicao de
**caracterizacao de sistema e requisitos**, e nao a invencao isolada de um novo
separador ou de uma nova modalidade de AAR.

### Pontos que o desenho experimental deve absorver

- **Posicao absoluta e separacao nao podem ser confundidas.** Giuliani e Brayda,
  a separacao por regioes e o FoVNet mostram que desempenho varia com a geometria
  completa.
- **Orientacao e uma pista de controle, nao uma verdade de atencao.** Korzepa,
  Higgins e Look Once to Hear deixam claro que intencao depende da tarefa e da
  interface.
- **Preservacao espacial precisa de metricas proprias.** Han et al., Corey e
  Singer e BinauralViT justificam medir erros de ITD/ILD alem de SI-SDR.
- **MBSTOI nao deve ser a unica evidencia.** O efeito teto observado em
  BinauralViT e as referencias imperfeitas de SPEAR/GiN mostram que uma metrica
  isolada pode ocultar diferencas relevantes.
- **Latencia deve ser medida, nao apenas declarada pelo tamanho do bloco.**
  Schuller, CATSE, Look Once to Hear e Aurchestra distinguem atraso algoritmico,
  tempo de inferencia e resposta da interface.
- **Oraculos e separadores reais respondem perguntas diferentes.** A superficie
  `ORACLE-TL` caracteriza tolerancia do pipeline; `PROC-X` adiciona supressao,
  distorcao, permutacao e erro espacial.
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

SPEAR e GiN devem aparecer na metodologia ou discussao de datasets. CATSE,
BinauralViT e Schuller sustentam as decisoes de causalidade, latencia e metricas.
Os trabalhos de taxonomia e experiencia do usuario podem ser citados de forma
mais economica para definir AAR e justificar a preservacao da cena.

## Resumo executivo

O conjunto revisado confirma que a ideia geral do sistema e cientificamente
plausivel e bem ancorada: AAR pode sobrepor conteudo controlado a cena real;
fontes ou classes podem ser separadas e remixadas; orientacao, olhar, contexto ou
sinais neurais podem expressar intencao; e saidas binaurais podem preservar
pistas espaciais. A literatura recente, entretanto, ja demonstra varias dessas
partes separadamente e, em Aurchestra, chega ao controle simultaneo de varias
classes em tempo real.

O valor novo do estudo JAES deve ser a ponte quantitativa entre essas partes. O
artigo pode determinar em quais geometrias uma politica gaussiana simples e
estavel, quanto atraso e vazamento o reforco tolera, como essas tolerancias mudam
entre HATS e configuracoes de microfone e onde separadores reais caem em relacao
ao oraculo. Esse enquadramento e mais preciso, menos vulneravel a precedentes e
mais util para projetar um sistema implementavel.
