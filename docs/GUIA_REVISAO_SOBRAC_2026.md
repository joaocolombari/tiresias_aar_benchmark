# Guia de revisão — Augmented Auditory Reality for Noise Reduction in Hearing Aids

**Finalidade:** preparar a versão final do artigo aceito com ajustes pela comissão do XXXI Encontro da SOBRAC, respondendo aos dois pareceres com o menor número possível de mudanças substantivas.

**Material conferido:** PDF de 12 páginas `Sobrac2026___Augmented_Auditory_Reality_for_Noise_Reduction_in_Hearing_Aids.pdf`, gerado em 17/09/2026, e os pareceres transcritos pelo autor. As páginas abaixo são as páginas do PDF, não de uma eventual versão anterior submetida aos avaliadores. O arquivo-fonte LaTeX e os scripts dos cinco experimentos não foram fornecidos; portanto, este guia indica verificações, não certifica a reprodutibilidade dos números.

## 1. Decisão editorial: revisão curta, mas não cosmética

O Avaliador 2 reconheceu a contribuição central — um **benchmark de engenharia em cinco experimentos**, com orientação da cabeça, BLE, respostas acústicas medidas e perturbações *offline*. Essa é a narrativa a preservar. Não há motivo, apenas por causa do parecer, para acrescentar participantes, novos experimentos, outro separador ou uma revisão bibliográfica extensa.

O parecer positivo, porém, **não anula** o pedido da comissão de fazer os ajustes apontados. O Avaliador 1 fez muitas perguntas de definição que cabem em poucas frases; também apontou uma dificuldade legítima de entender como os blocos se conectam. Trate o tom do parecer como irrelevante e responda objetivamente a todos os itens. A meta é tornar o método auditável sem transformar o artigo em outro estudo.

**Orçamento sugerido:** manter as 12 páginas ou, se a SOBRAC permitir, crescer no máximo cerca de meia página. Preferir substituir frases vagas, condensar repetições e melhorar a Figura 1/legendas. Não alterar resultados para fazê-los concordar com uma narrativa sem conferir os scripts.

### Três correções que não devem ser tratadas como mera terminologia

1. **Topologia da saída de áudio:** a Eq. (4), p. 3, mostra remixagem dos objetos separados; a Seção 4.5, p. 10, usa cena acústica ao vivo mais reforço de estimativas atrasadas. São configurações diferentes. Definir ambas e indicar exatamente qual alimenta cada experimento/figura. Se o código não corresponder ao texto, corrigir os resultados afetados ou restringir a alegação.
2. **Eq. (5), p. 4:** hoje é apenas `θ_h − θ_ref`. Dar nome ao erro e, por se tratar de uma volta de 360°, explicitar o cálculo circular. Conferir se o código realmente usa essa convenção antes de mudar a equação.
3. **Agradecimentos, p. 12:** há campos de número de projeto e nome de professor visivelmente vazios/encobertos. Completar com informação confirmada ou remover as frases incompletas antes de enviar a versão final. Não inventar números ou nome.

## 2. Passo a passo de edição

### Passo 0 — Congelar a versão aceita e localizar as fontes

- [ ] Guardar o PDF recebido, o e-mail com os pareceres, o LaTeX/BibTeX e os scripts da versão submetida em uma pasta de referência somente leitura.
- [ ] Criar uma cópia de trabalho para a versão corrigida; anotar data e identificador do PDF final.
- [ ] Localizar os scripts/dados usados nas Figuras 4–10 e na Tabela 1, sobretudo o ramo que gera a Figura 10. **Não** usar a aplicação Conv-TasNet/ICASSP como substituta deste benchmark Tiresias; são linhas de publicação distintas.
- [ ] Confirmar com as normas/comissão somente o formato e o prazo da versão final, sem presumir que o aceite dispensa resposta aos pareceres.

### Passo 1 — Consertar o mapa conceitual (pp. 1–3; Fig. 1)

- [ ] Definir **AAR** na primeira ocorrência como a **arquitetura/representação de cena auditiva por objetos sonoros controláveis**, não como uma métrica, um único algoritmo ou uma simulação inteira.
- [ ] Definir o **modelo de atenção** como a **lei de ganho angular gaussiana** que recebe a orientação da cabeça e atribui um ganho a cada objeto. É controle de nível por fonte, **não** um beamformer físico nem um modelo validado de atenção humana.
- [ ] Acrescentar uma frase que distinga o **sistema conceitual** do **que foi executado**: Experimentos I–II medem o caminho de controle e as respostas acústicas; Experimentos III–V são análises *offline* com fala e perturbações controladas. Não foi demonstrado um aparelho auditivo clínico em operação ponta a ponta.
- [ ] Ajustar a Fig. 1 ou sua legenda para diferenciar com clareza: (a) IMU → Tiresias → BLE → yaw → ganho; (b) dois sinais acústicos → imagens de fonte/respostas medidas → remixagem; (c) saídas e métricas. Marcar o estágio de separação como **assumido/ideal ou degradado sinteticamente**, conforme cada experimento, em vez de sugerir que um separador real foi avaliado.
- [ ] Explicar em uma frase por que o Experimento I pertence ao artigo: sua precisão, deriva e cadência de atualização limitam a entrada do controlador; ele **não mede redução de ruído diretamente**.

### Passo 2 — Fechar a notação e a geometria (Seção 2, pp. 2–3)

- [ ] Expandir **IMU** (*inertial measurement unit*) na primeira ocorrência e dizer o que ela mede no Tiresias (sinais inerciais usados para estimar a orientação/yaw). Expandir **BMI270** como o modelo do sensor inercial; não o apresentar como algoritmo de separação.
- [ ] Explicar que `q = [q_w,q_x,q_y,q_z]` é um quatérnio unitário de orientação: `q_w` é a componente escalar e `q_x,q_y,q_z` são as vetoriais. Declarar referencial, eixo frontal, sinal de yaw e se os ângulos `−30°/+30°` são relativos à posição frontal inicial. Confirmar a convenção efetiva no código.
- [ ] Trocar **“monophonic sources”** por **“two distinct single-channel speech signals”**. Elas não são iguais: contêm falas diferentes; A e B são atribuições espaciais às caixas em `−30°` e `+30°`. “Monophonic” não significa “monotonic”.
- [ ] Declarar que as duas caixas são do mesmo modelo, mas têm transferências acústicas medidas separadamente. A diretividade real das caixas e o recinto entram nas respostas medidas; não afirmar fontes omnidirecionais, campo livre ou diretividade quantificada se isso não foi medido.
- [ ] Definir `α_s` como separação angular entre direção frontal da cabeça e fonte `s`, em graus (ou converter para radianos na função); `σ` como **largura angular ajustável** da gaussiana, na mesma unidade de `α_s`; `A_s` como peso adimensional; `B_max` como ganho máximo em dB. Dizer que `σ` é parâmetro de projeto, **não** uma propriedade física medida do sensor ou da fonte.
- [ ] Esclarecer que cada fonte recebe **seu próprio** ganho. Quando a cabeça olha para A, `α_A=0` e A recebe o ganho máximo; B está a outra distância angular e recebe outro ganho. Não é necessário nem possível alinhar simultaneamente a cabeça às duas fontes separadas.
- [ ] Indicar que a Eq. (2) aplica reforço de 0 a `B_max` dB: fora do foco, o ganho tende a **0 dB (fator linear 1)**, não a zero de amplitude. A Eq. (3) inclui um fator de distância igual a 1 nas duas caixas deste experimento; se faltar espaço, deslocar a regra geral de distância para uma frase de limitação.

### Passo 3 — Resolver a formulação do sinal antes de tocar nos resultados (Eq. 4 e Seção 4.5)

- [ ] Desenhar, ao lado do código, as duas saídas que o texto parece usar:

  `y_obj,e[n] = Σ_s g_s[n] x̂_s,e[n]`  — **remixagem de objetos separados** (Eq. 4 atual, com notação consistente para o ganho).

  `y_overlay,e[n] = Σ_s x_s,e[n] + Σ_s (g_s[n]−1) x̂_s,e[n−d]`  — **cena original + reforço atrasado**, com `d` como atraso da estimativa; no caso sem atraso, a estimativa perfeita reduz à remixagem ideal.

- [ ] Conferir se, no código, o primeiro somatório do *overlay* é a cena medida/não separada e se o segundo usa imagens de fonte com o mesmo referencial de nível e os mesmos canais. **Não** somar a cena original a `g_s x̂_s` sem subtrair a parcela unitária: isso duplica a fonte no caso perfeito.
- [ ] Criar uma pequena tabela no método ou um complemento na legenda da Fig. 1: **Experimento III / IV / V-leakage / V-delay → topologia efetiva da saída**. Preencher pela implementação, não por inferência deste guia.
- [ ] Se as duas topologias foram de fato usadas, dizer por quê: a de objetos isolados avalia seletividade de ganho; a de *overlay* avalia especificamente o desencontro temporal com uma cena acústica imediata. Não comparar os números das duas como se fossem a mesma condição.
- [ ] Conferir se os valores de TIR/STOI, a legenda da Fig. 10 e as conclusões correspondem a essa escolha. Se uma fórmula estiver errada apenas no texto, corrigir a fórmula; se o processamento estiver errado, recalcular **somente** as figuras/tabelas afetadas. Se não houver tempo para recalcular, retirar a inferência de “requisito” baseada nela.

### Passo 4 — Tornar os Experimentos I–II inteligíveis sem criar ensaio novo (Seção 3.1, pp. 4–5)

- [ ] Identificar a **placa Tiresias** como hardware físico de pesquisa que carrega o IMU/BLE e foi fixado ao conjunto giratório. Diferenciá-la claramente da plataforma ou do ecossistema de desenvolvimento descrito na referência [11].
- [ ] Dizer explicitamente que BLE é o **canal de telemetria de orientação** para o controlador, não o método de redução de ruído. A cadência BLE foi medida; a latência absoluta sensor→host **não** foi medida com relógios sincronizados. Manter essa limitação nas Seções 4–5.
- [ ] Substituir Eq. (5) por uma definição nomeada, se fiel ao código: `e_θ = wrap_{[−180°,180°)}(θ_h−θ_ref)`. Definir `θ_ref` (marcação física) e `θ_h` (yaw estimado do quatérnio), convenção de sinal, e como `360°` é tratado como fechamento, não amostra independente de orientação.
- [ ] Especificar em 2–3 frases o sinal de excitação acústica efetivamente usado para obter as respostas impulsivas (por exemplo, varredura senoidal **somente se foi isso mesmo**): faixa de frequência, duração, nível ou ao menos condição relativa, e procedimento de inversão/deconvolução. O PDF atual informa 48 kHz, duas repetições e interface, mas não define a excitação.
- [ ] Definir **referência elétrica** como o canal capturado diretamente do sinal efetivamente enviado ao alto-falante, indicando em que ponto da cadeia ele foi medido; definir **resposta estimada** como a resposta obtida por deconvolução para cada caixa–ângulo–microfone. Revisar se essa descrição coincide com a ligação elétrica real.
- [ ] Dizer se a sala era comum, tratada ou anecoica, informar ao menos dimensões/distâncias/condições disponíveis e, se medido, `RT60` ou outro índice. **Não** presumir campo livre: as respostas de duas vias incluem reflexões do ambiente. Se as condições não foram registradas, assumir claramente “room-specific measured two-channel responses” e limitar a generalização.
- [ ] Descrever os M23R nas laterais do manequim como **arranjo laboratorial de dois canais** que aproxima a geometria bilateral de captação, **não** como representação validada de um aparelho específico, microfones intra-auriculares ou HRTF individual. A Seção 4.2 já reconhece que a validação não demonstra percepção binaural; aproveitar esse texto.
- [ ] Explicar a reconvolução em uma frase: referência elétrica da repetição `r` convolvida com resposta estimada `ĥ` para prever a gravação do microfone; mesma repetição = checagem otimista, repetição cruzada = teste de repetibilidade. Definir o intervalo/recorte temporal aplicado às métricas, se relevante para SDR/NRMSE.

### Passo 5 — Precisão nas alegações e revisão numérica localizada (Seções 4–6)

- [ ] Preservar os cinco experimentos e os principais resultados; não introduzir medições novas só para responder ao avaliador.
- [ ] Trocar afirmações de “noise reduction in hearing aids” realizadas por afirmações de **benefício objetivo em benchmark offline** e requisitos de subsistemas. O título pode permanecer, mas resumo e conclusão devem deixar claro o caráter pré-clínico.
- [ ] Distinguir `40,7 Hz`/intervalos de notificações BLE de latência fim a fim. Na p. 6, “a 95% confidence interval of 40.7 ms” parece confundir **percentil 95 de intervalo** com intervalo de confiança; a Tabela 1 usa P95. Corrigir a terminologia após conferir os cálculos. O valor `59,4 ms` deve ser rotulado corretamente como P99, se for esse o caso.
- [ ] Dizer que RMSE de yaw `0,47°` é **após correção linear retrospectiva**; o dado que limita o uso em tempo real é a deriva sem âncora absoluta. Não sugerir que esse RMSE é desempenho online.
- [ ] Manter `σ=30°` como melhor opção **na geometria ±30°, ganho máximo de 10 dB e critério de TIR adotados**, não como ótimo universal.
- [ ] Separar “atraso de controle emulado” de “atraso de estimativa de fonte emulado” e de “latência física medida”. A hipótese de atraso de 20 ms exceder o critério de perda STOI só vale para a configuração de *overlay* e referência escolhidas, não para todos os aparelhos auditivos.
- [ ] Fazer uma leitura de consistência da frase final da Seção 6: o resumo informa perdas de vários dB acima de aproximadamente 80 ms, mas a Seção 4.4 relata até 1,35 dB em 80 ms para `σ=30°`. Formular de modo compatível com os dados, por exemplo: perdas maiores aparecem principalmente em 160–200 ms e movimento mais rápido.
- [ ] Conferir se “separator SDR” em Experimento V é parâmetro nominal de vazamento **sintético**, e não desempenho de um separador real. Escrever isso junto à Fig. 9; não atribuir os valores a um modelo implementado.

### Passo 6 — Fechar bibliografia, agradecimentos e versão final

- [ ] Preservar as 14 referências existentes. Adicionar referência apenas se uma nova afirmação factual realmente exigir apoio; o principal problema é explicação do próprio método, não falta de citações.
- [ ] Conferir se [11] descreve corretamente a placa Tiresias e se o nome da plataforma/hardware é usado de modo consistente.
- [ ] Completar ou remover os trechos vazios de CAPES/CNPq/FAPESP e da homenagem na p. 12, com confirmação dos coautores/financiadores. Agradecimento incompleto é uma correção editorial obrigatória, independente dos pareceres.
- [ ] Revisar siglas na primeira ocorrência, unidades, símbolos em equações/figuras, Tabela 1, e referências cruzadas após qualquer reordenação.
- [ ] Compilar e inspecionar visualmente as 12 páginas; conferir que as Figuras 1–10 e a Tabela 1 continuam legíveis e que não aparecem campos em branco.
- [ ] Produzir uma carta curta de resposta ponto a ponto, referindo seção/página da versão final. Enviar o artigo corrigido e a carta conforme as instruções da comissão.

## 3. Matriz de resposta aos pareceres

Esta matriz evita deixar perguntas do Avaliador 1 sem resposta, mas concentra a edição em poucos locais. “Texto” significa 1–3 frases ou legenda; “conferir” significa comparar com código/protocolo antes de afirmar.

| Comentário | Ação mínima no artigo | Onde | Prioridade |
|---|---|---|---|
| AAR e ligação com aparelhos auditivos pouco claros | Definir arquitetura por objetos e o papel do ganho por orientação; declarar benchmark, não aparelho clínico | Resumo, Introdução, Fig. 1 | Alta |
| “Attention model” indefinido | Definir lei de ganho angular, entrada yaw e saída `g_s`; negar equivalência a beamformer físico | Seção 2, Eq. 2 | Alta |
| IMU/BMI270: o que mede? | Expandir siglas e identificar medida inercial → orientação estimada | Seções 2 e 3.1 | Média |
| Fontes “monophonic/monotonic”, iguais ou não | Corrigir termo; falas distintas de canal único atribuídas a A/B | Seções 2 e 3.2 | Média |
| Diretividade das fontes | Explicar mesmo modelo de caixa, direções distintas, respostas medidas incluem diretividade/ambiente sem quantificá-las | Seção 3.1 | Média |
| Componentes de `q` | Definir componentes e referencial/convenção de yaw | Seção 2, Eq. 1 | Média |
| Cabeça não pode alinhar-se às duas fontes | Explicar `α_A` e `α_B` independentes, logo ganhos simultâneos diferentes | Seção 2, Fig. 2 | Média |
| `A_s`, `α_s`, `σ` e unidades | Definir peso, distância angular e largura em graus; parâmetro de projeto | Seção 2, Eq. 2 | Média |
| O que é a placa Tiresias? | Nomear hardware físico e diferenciar de framework/ecossistema | Seção 3.1, ref. [11] | Média |
| Relação entre BLE e redução de ruído | Descrever BLE como telemetria de yaw do caminho de controle; não áudio | Fig. 1, Seções 3.1 e 5 | Alta |
| Experimento I não mede redução de ruído | Declarar que mede qualidade temporal/angular da entrada do controlador | Abertura da Seção 3 | Alta |
| Eq. 5 é expressão sem erro definido | Nomear `e_θ` e usar diferença circular compatível com o código | Seção 3.1, Eq. 5 | Alta |
| Arranjo de microfones representa qual aparelho? | Limitar a protótipo laboratorial de dois canais, não modelo clínico específico | Seções 3.1 e 4.2 | Média |
| Referência elétrica, resposta estimada, sinal e sala | Definir canal, estímulo real, faixa, deconvolução e condições de sala | Seção 3.1 | Alta |
| Campo livre e reverberação | Dizer que o método usa respostas **medidas na sala**; discutir limitação de generalização, sem alegar campo livre | Seções 3.1, 4.2 e 5 | Alta |
| Avaliador 2 recomenda publicação sem ressalvas | Agradecer; manter a contribuição e os cinco experimentos; não responder com novos resultados não solicitados | Carta de resposta | — |

## 4. Frases curtas sugeridas para inserir em inglês

Adaptar à implementação antes de colar. Estas frases resolvem conexões conceituais sem reescrever o artigo.

**Depois da definição de AAR na Introdução:**

> In this study, AAR denotes an object-based audio-control framework rather than a standalone separation algorithm: source estimates are represented as spatially labeled objects whose gains are controlled by the listener's head orientation. The present experiments evaluate component-level requirements and offline simulations, not a clinically deployed hearing aid.

**Na abertura da Seção 3:**

> Experiments I and II characterize the measured control signal and the two-channel acoustic responses required by the benchmark; neither experiment alone measures speech enhancement. Experiments III–V use these measurements in controlled offline evaluations of object-level gain, control delay, and source-estimate impairments.

**Após a Eq. (2):**

> The attention model is a scalar, source-specific gain law, not a physical beamformer. Here, `α_s` is the angular separation between the head-forward direction and source `s`, `σ` is a chosen angular width in the same units, `A_s` is dimensionless, and `B_max` is the maximum boost in dB. The two spatially distinct sources therefore receive independently computed gains.

**Na descrição de Experimento I:**

> The Tiresias board is the physical research hardware carrying the inertial sensor and BLE telemetry used here. Its orientation stream controls the gain model; BLE is not itself an audio-enhancement method. The measured notification intervals do not establish absolute sensor-to-host latency.

**No Experimento II, apenas depois de conferir protocolo e ligação:**

> The electrical reference is the simultaneously recorded copy of the signal driving the selected loudspeaker. The estimated response is obtained from the recorded excitation and microphone signal for each loudspeaker, angle, repetition, and channel. These room-specific responses include direct sound and reflections; no free-field propagation is assumed.

**Antes da análise de atraso de fonte na Seção 4.5:**

> The source-delay experiment uses a live-scene-plus-reinforcement output, which is distinct from the separated-object remix in Eq. (4). This configuration isolates the effect of mixing a current acoustic scene with delayed source estimates; the resulting STOI losses should therefore be interpreted for this configuration only.

## 5. Carta de resposta: estrutura curta e tom

Abrir com agradecimento à comissão e aos dois avaliadores. Dizer que a versão corrigida **preserva os cinco experimentos e seus dados**, esclarece arquitetura, notação, protocolos e limitações, e corrige as inconsistências identificadas. Não argumentar que o Avaliador 1 deve ser desconsiderado por causa do aceite ou do parecer do Avaliador 2.

Para cada linha da matriz, usar três partes: **comentário resumido → alteração concreta → seção/página**. É aceitável agrupar perguntas conexas em 4–5 respostas temáticas: (1) conceitos e Figura 1; (2) geometria e equações; (3) hardware/BLE e Experimento I; (4) acústica/Experimento II; (5) escopo dos resultados e limitações. Ao Avaliador 2, agradecer o reconhecimento e informar que os esclarecimentos não mudam a contribuição central. Se algum dado solicitado não foi medido (por exemplo, latência absoluta, RT60 ou diretividade polar), declarar essa limitação; não preencher lacunas com suposições.

## 6. Critério de pronto para envio

O artigo está pronto quando um leitor consegue responder, apenas pelo método: **o que AAR significa neste estudo; qual sinal o Tiresias fornece; quais partes foram medidas e quais foram simuladas; de onde vêm as duas imagens acústicas; como os ganhos são aplicados; qual topologia gera cada resultado; e o que as métricas não demonstram**. Além disso, a Eq. (5), a terminologia P95/P99, a conclusão sobre atraso e os agradecimentos devem estar coerentes com os dados e com a versão final renderizada.

Se a inspeção do código revelar divergência real na topologia de áudio, **pare antes da submissão e corrija apenas os resultados afetados**. Essa é a única possibilidade identificada neste guia que pode justificar reprocessamento; os demais pontos cabem predominantemente em texto, equação, legenda e carta.
