---
title: "Handoff técnico — validação causal de separação binaural no benchmark AAR"
subtitle: "Extensão conservadora do artigo SOBRAC XXXI (2026) para a Special Issue JAES Audio for Extended Reality"
date: "09 de novembro de 2026"
lang: pt-BR
geometry: margin=2.0cm
fontsize: 10pt
mainfont: "DejaVu Serif"
sansfont: "DejaVu Sans"
monofont: "DejaVu Sans Mono"
colorlinks: true
linkcolor: NavyBlue
urlcolor: NavyBlue
header-includes:
- \usepackage{microtype}
- \usepackage{amsmath}
- \usepackage{booktabs}
- \usepackage{longtable}
- \usepackage{array}
- \usepackage{enumitem}
- \setlength{\emergencystretch}{3em}
---

# Resumo executivo e hipótese

**Propósito.** Elevar o rigor científico do artigo *Augmented Auditory Reality for Noise Reduction in Hearing Aids*, publicado nos anais do XXXI Encontro da SOBRAC, concentrando a extensão JAES nas **especificações do caminho de separação** e na interação entre geometria das fontes, seletividade espacial, vazamento e atraso. A orientação da cabeça será uma variável conhecida do benchmark, não um subsistema experimental.

**Hipótese testável, não conclusão prévia.** Uma estimativa binaural por mascaramento tempo-frequência, com pouco contexto e calibração espacial prévia, pode oferecer seletividade AAR mensurável, mas seus erros de supressão de alvo, vazamento e atraso podem reduzir — ou anular — o benefício sugerido pelo Experimento V idealizado.

**Ponto editorial.** O trabalho não pretende reivindicar a invenção de um novo separador, um algoritmo de localização, um aparelho auditivo operacional ou ganho perceptual em ouvintes. Trata-se de **uma extensão empírica de engenharia** de um benchmark existente. A versão JAES combina fala anecoica do EARS com HRIRs anecoicas da MMHR-HRIR para caracterizar como posição e separação angular entre fontes condicionam o realce. Três HATS e canais intra-auriculares/BTE verificam se as tendências dependem do receptor. As BRIRs próprias da SOBRAC permanecem como referência de continuidade e não são misturadas silenciosamente às HRIRs anecoicas.

**Fronteira de viabilidade.** O código poderá ser executado offline em modo streaming estritamente causal, mas isso **não equivale** a uma medição de latência ponta a ponta em hardware auditivo. A versão JAES não repetirá a caracterização de IMU/BLE: esses resultados pertencem ao artigo SOBRAC e serão citados apenas para contextualizar a origem possível do sinal de controle.

# 1. O que exatamente será mantido do paper

## 1.1. Estrutura original (não modificar sem motivo)

A versão SOBRAC contém os seguintes cinco experimentos:

| Exp. | Conteúdo original | Plano para a versão JAES |
|:--|:--|:--|
| I | IMU/BLE: deriva de yaw, taxa e jitter de notificação | **Não repetir**; citar a SOBRAC como caracterização anterior do caminho de orientação |
| II | Aquisição/reconvolução de respostas de dois canais | Manter as BRIRs próprias somente como condição secundária de continuidade |
| III | Sensibilidade da largura gaussiana $\sigma$ em $\pm30^\circ$ | Ampliar para várias posições e separações com a MMHR-HRIR |
| IV | Sensibilidade ao atraso do controle de orientação ($\tau_c$) | Usar apenas como referência; o foco novo é o atraso da estimativa de fonte |
| V | Vazamento sintético e atraso do caminho de reforço | Substituir a perturbação exclusivamente sintética por comparação entre separadores e oráculos |

O artigo original usou 100 pares não sobrepostos de fala, seis segundos por par, derivados de uma seleção do LibriSpeech *dev-clean*; condições comuns entre cenários; fontes físicas independentes em $-30^\circ$ e $+30^\circ$; e respostas acústicas medidas em 37 posições da plataforma, com duas repetições por posição e alto-falante. Na extensão JAES, o **EARS (Expressive Anechoic Recordings of Speech)** passa a ser o corpus principal para a avaliação controlada. O processamento de AAR permanece offline, com parâmetros controlados de vazamento e atraso. Não converter esses parâmetros em afirmações de medições reais de atraso fim a fim.

## 1.2. Modelo AAR intocável

Para orelha $e\in\{L,R\}$:

$$
 y_e[n]=x_{A,e}[n]+x_{B,e}[n]
 +(g_A[n]-1)\hat x_{A,e}[n]
 +(g_B[n]-1)\hat x_{B,e}[n].\tag{1}
$$

Aqui $x_{s,e}$ é a imagem acústica **real** da fonte $s$, $\hat x_{s,e}$ é a estimativa da mesma imagem disponível no caminho digital e $g_s[n]\ge1$ é o ganho de atenção original. Preservar a lei gaussiana do artigo:

$$
 A_s[n]=\exp\left[-\frac{\alpha_s[n]^2}{2\sigma^2}\right],\qquad
 g_s[n]=10^{B_{\max}A_s[n]/20},\quad B_{\max}=10\ \mathrm{dB}.\tag{2}
$$

**Não substituir (1) por** $y=g_A\hat x_A+g_B\hat x_B$ quando as estimativas têm atraso, pois isso elimina exatamente a interferência entre o campo acústico e o reforço digital que o artigo estuda. Não incluir atenuação nova nem alterar a função de atenção no experimento principal.

# 2. Método de separação proposto

## 2.1. Escolha e enquadramento bibliográfico

Implementar uma versão **simplificada e determinística de binaural time-frequency masking** baseada em interaural level difference (ILD) e interaural phase difference (IPD), com protótipos calibrados a partir de BRIRs do próprio experimento. O princípio é clássico: explorar diferenças espaciais para atribuir pontos tempo-frequência às fontes. Roman, Wang e Brown (2003) estudam segregação de fala baseada em pistas de localização e estimativa de máscaras; Yılmaz e Rickard (2004) formalizam separação por mascaramento tempo-frequência e suas limitações quando as fontes se sobrepõem. Nossa implementação não reproduz exatamente nenhum dos dois métodos: **não reivindicar equivalência experimental com seus resultados**.

Alternativas não escolhidas agora: IVA/ICA convolutiva (convergência e ambiguidades de permutação/escala), separadores neurais (janela/contexto e dependências), MWF adaptativo (necessidade de estimativas adicionais de covariância e decisões de projeto) e LCMV com inversão direta do modelo de dois canais (condicionamento sensível e artefatos espectrais). Nenhuma é intrinsecamente inadequada, mas aumentam o escopo.

## 2.2. Modelo acústico e geometria

Para dois sinais fonte $s_A,s_B$:

$$
 x_e[n]=\sum_{s\in\{A,B\}}(h_{e,s}^{(\theta)}*s_s)[n],\qquad
 x_e=x_{A,e}+x_{B,e},\quad e\in\{L,R\}.\tag{3}
$$

$h_{e,s}^{(\theta)}$ representa a resposta binaural correspondente à direção relativa entre a cabeça e a fonte $s$. Para reproduzir a condição SOBRAC, podem ser usadas as BRIRs próprias com os alto-falantes físicos em $\pm30^\circ$. Para a caracterização espacial ampliada da JAES, $h_{e,s}^{(\theta)}$ será selecionada das HRIRs anecoicas da MMHR-HRIR. Diferentes geometrias são formadas escolhendo duas posições medidas no mesmo HATS. A direção relativa deve ser calculada por $\theta_{rel}=\operatorname{wrap}(\theta_{source}-\theta_{head})$ usando a convenção azimutal documentada no arquivo SOFA.

## 2.3. Protótipos espaciais a partir das respostas binaurais

Para cada orientação $\theta$ e fonte $s$, extrair um trecho inicial da **mesma região temporal** da resposta L/R. Nas BRIRs próprias, o trecho inclui a propagação direta e o mínimo possível da cauda reverberante. Para a MMHR-HRIR, usar os arquivos curtos `_s`, truncados pelos autores em 6,66 ms para remover a reflexão da estrutura de medição:

$$
 H_{e,s}^{(\theta)}[k]
 =\operatorname{DFT}_N\!\left\{w_h[m]h_{e,s}^{(\theta)}[m+n_0]\right\}[k].\tag{4}
$$

O índice $n_0$ deve ser **comum às duas orelhas para a mesma fonte**, incluindo pré-roll adequado, para não remover artificialmente o ITD. A janela/tamanho de gate deve ser declarada e verificada visualmente; uma escolha inicial é 4–5 ms para $N=256$ (e 5–8 ms para $N=512$), ajustada à medição real; o gate completo deve caber em $N$ amostras. Proteger bins nos quais $|H_L|$ ou $|H_R|$ é pequeno.

Definir protótipos:

$$
 \mu_{L,s}^{(\theta)}[k]
 =20\log_{10}\frac{|H_{L,s}^{(\theta)}[k]|+\varepsilon}
 {|H_{R,s}^{(\theta)}[k]|+\varepsilon},\qquad
 \mu_{\phi,s}^{(\theta)}[k]
 =\arg(H_{L,s}^{(\theta)}[k]H_{R,s}^{(\theta)}[k]^*).\tag{5}
$$

Construir a calibração com repetição 1 e avaliar usando repetição 2, **sem usar os sinais de fala de teste para ajustar $T,\sigma_L,\sigma_\phi$ ou bandas**. Pode-se inverter as repetições em uma análise de robustez secundária; as duas não são salas independentes. Arquivar a convenção de canais: $L$ primeira coluna, $R$ segunda; fonte $A=-30^\circ$, $B=+30^\circ$; azimute relativo $\theta_{rel}=\theta_{fonte}-\theta_{head}$, com wrap apropriado.

## 2.4. Separação por quadro

Tomar uma STFT **causal em blocos** das duas entradas simultâneas. Em cada bin $(k,t)$:

$$
 \mathrm{ILD}[k,t]=20\log_{10}
 \frac{|X_L[k,t]|+\varepsilon}{|X_R[k,t]|+\varepsilon},\qquad
 \mathrm{IPD}[k,t]=\arg(X_L[k,t]X_R[k,t]^*).\tag{6}
$$

A função de distância do bin ao protótipo $s$ é:

$$
 d_s[k,t]=w_L[k]\,\frac{(\mathrm{ILD}[k,t]-\mu_{L,s}[k])^2}{\sigma_L^2}
 +w_\phi[k]\,\frac{2\{1-\cos(\mathrm{IPD}[k,t]-\mu_{\phi,s}[k])\}}{\sigma_\phi^2},\tag{7}
$$

com pesos de confiabilidade espectral. Inicialmente, priorizar IPD em frequências baixas (até aproximadamente 1,5 kHz) e ILD nas frequências mais altas; usar transição suave. Os pesos e limiares são parâmetros de engenharia, **não valores validados**. Em bins muito fracos, retornar máscara neutra $0{,}5$ para evitar classificação induzida por ruído ou fase indefinida.

Calcular máscara suave complementar:

$$
 M_A[k,t]=m_{\min}+(1-2m_{\min})
 \frac{\exp(-d_A[k,t]/T)}{\exp(-d_A[k,t]/T)+\exp(-d_B[k,t]/T)},
 \qquad M_B[k,t]=1-M_A[k,t].\tag{8}
$$

$T>0$ é temperatura (conferir na implementação a escala efetiva), e $m_{\min}\in[0,0{,}5)$ é piso de máscara. Numerador/denominador devem ser implementados com log-sum-exp ou sigmoid estável; evitar overflow. Um filtro temporal causal de primeira ordem, aplicado ao $M_A$, pode reduzir *musical noise* e variações abruptas; definir $M_B=1-M_A$ após o filtro.

Para cada fonte e orelha:

$$
 \hat X_{s,e}[k,t]=M_s[k,t]\,X_e[k,t].\tag{9}
$$

**Mesma máscara para L/R:** preserva, em cada bin, a razão interaural **da mistura** porque a máscara é escalar e comum, mas não assegura ILD/ITD corretos de cada fonte isolada. Avaliar erros espaciais, não anunciar sua preservação sem medi-los.

**Limitação irredutível:** a máscara atua sobre a mistura; componentes das duas fontes no mesmo bin recebem o mesmo coeficiente. A identidade $M_A+M_B=1$ implica complemento/reconstrução da mistura, **não** separação perfeita.

# 3. Implementação realmente causal (não confundir com processamento offline em lotes)

## 3.1. Configuração inicial

| Parâmetro | Piloto P0 | Alternativa P1 |
|:--|--:|--:|
| Frequência de amostragem | 48.000 Hz | 48.000 Hz |
| FFT / janela $N$ | 256 amostras | 512 amostras |
| Hop $H$ | 128 amostras | 128 amostras |
| Duração da janela | 5,33 ms | 10,67 ms |
| Período por bloco | 2,67 ms | 2,67 ms |
| Atraso nominal do WOLA especificado $D=N-H$ | 128 amostras, 2,67 ms | 384 amostras, 8,00 ms |
| Máscara / canais | 2 objetos, 2 orelhas | idem |
| Contexto passado | somente buffer de $N$ amostras + estado de máscara | idem |

**Importante:** $D=N-H$ é a latência de alinhamento nominal **do escalonamento de WOLA adotado neste handoff**, não uma lei universal para STFT nem a latência total da plataforma. Confirmar com teste de impulso. Quando a orientação/máscara muda, a saída pode ter efeitos de memória associados à janela; medir atraso operacional e trajetória de orientação separadamente.

O código de referência `src/binaural_mask.py` implementa uma rotina de blocos de entrada $(H,2)$ e saída $(2,H,2)$ (fonte, amostras, orelha), com anéis de análise/síntese, janela sqrt-Hann e normalização WOLA por soma dos produtos das janelas. `run_streaming_with_components` reaplica as mesmas máscaras às imagens acústicas individuais para obter a decomposição exata de vazamento em sinais artificiais. `src/aar_evaluation.py` implementa a lei de ganhos original e a composição de reforço para integração e testes. Não utiliza `center=True`, janelas futuras, estatísticas de todo o arquivo nem normalização baseada no sinal futuro.

## 3.2. Contrato de interface

```python
# input: float32[hop, 2] = [L, R], entradas síncronas
# template atual: float32/float64[2, n_fft//2+1] para ILD e IPD
# output: float32[2, hop, 2] = [objeto, bloco, ouvido]
separator.set_templates(ild_db, ipd_rad)
objects = separator.process_block(stereo_block)
# O módulo AAR consome objects e os ganhos g_A(t), g_B(t).
```

Configurar `fs`, `N`, `H`, máscara mínima, pesos de frequência e coeficiente de suavização **antes** dos testes. Cada arquivo de teste reinicializa o estado do separador; não permitir vazamento temporal entre amostras de fala. O último bloco deve ser completado com zeros; descartar corretamente o *tail* e armazenar metadados temporais, sem compensar o atraso físico dentro do som adicionado.

## 3.3. Latência e custo do separador

1. **Atraso algorítmico do separador ($D$):** atraso de índice amostral identificado por ensaio de impulso; o bloco de reforço é atrasado em relação ao campo acústico original.
2. **Tempo de execução por bloco ($t_{\mathrm{exec}}$):** em CPU, distribuição p50/p95/p99. Para manter streaming em um host, exigir que o pior caso observado seja compatível com $H/f_s$, com margem; isso não é garantia *hard real-time*.
Latência de IMU, BLE, ADC/DAC ou transporte entre dispositivos não faz parte da avaliação JAES. Registrar separadamente $D$ e $t_{\mathrm{exec}}$. A afirmação admissível será **"processamento algorítmico causal por quadros curtos em software"**, não **"aparelho auditivo em tempo real validado"**.

# 4. Matriz experimental: pequena e informativa

## 4.1. Corpus de fala e preparação dos sinais

O corpus principal será o [EARS](https://github.com/facebookresearch/ears_dataset), composto por gravações anecoicas fullband em 48 kHz e com diversidade de falantes. Essa escolha evita introduzir uma resposta de sala não controlada antes da convolução com as BRIRs medidas. O CEC2 não será usado como fonte de excitação no experimento controlado: suas cenas nativas já incorporam acústica de sala, respostas espaciais e movimento. Uma avaliação posterior com cenas nativas do [CEC2](https://claritychallenge.org/docs/cec2/data/cec2_data) poderá ser incluída como teste secundário de generalização, sem reconvolução pelas BRIRs do experimento principal.

Para a análise principal:

- selecionar fala lida em voz normal, excluindo inicialmente sussurro, fala emocional e outras condições expressivas que acrescentem fatores de produção vocal;
- formar 100 pares de segmentos de 6 s, sempre com falantes distintos, com amostragem determinística e diversidade de sexo, idade e identidade de falante conforme os metadados disponíveis;
- impedir sobreposição temporal ou reutilização do mesmo segmento e registrar `speaker_id`, `utterance_id`, intervalo original, hash do arquivo, seed e ganho aplicado;
- remover apenas silêncios marginais por um procedimento reproduzível, sem redução de ruído, dereverberação ou normalização dinâmica;
- normalizar cada fonte pelo **nível de fala ativa**, antes da convolução, e não pelo RMS do arquivo completo;
- usar nível ativo igual entre A e B na condição principal, correspondente a diferença nominal de 0 dB;
- aplicar cada resposta binaural aos sinais mestre em 48 kHz e preservar as imagens acústicas isoladas de A e B como referência;
- não normalizar separadamente as saídas após a convolução ou o processamento. Se for necessário evitar clipping ao exportar áudio, aplicar um único fator comum a todas as condições da mesma cena e registrar esse fator.

A diferença relativa de nível entre as fontes será tratada como fator experimental de robustez, e não incorporada silenciosamente à preparação do corpus. A análise P1 mantém offsets nominais de $-10$, 0 e $+10$ dB, aplicados aos sinais secos depois da normalização por fala ativa e antes das respostas binaurais. Assim, a condição de 0 dB mede o efeito de geometria e separação com níveis de fonte igualados, enquanto as condições laterais medem a robustez a desequilíbrio de nível. O SIR resultante deve ser reportado por orelha após a renderização, sem compensar as diferenças físicas introduzidas pelas respostas espaciais.

Se um separador exigir outra taxa de amostragem, o sinal mestre e a renderização pela resposta espacial permanecerão em 48 kHz. A conversão para a taxa nativa do separador e o retorno a 48 kHz deverão ser idênticos em `ORACLED` e na condição processada correspondente, com atraso e filtragem do resampling registrados.

## 4.2. Corpus espacial de respostas impulsivas

O corpus espacial principal será a [Multiple-Model High-Resolution HRIR Database (MMHR-HRIR)](https://zenodo.org/records/2582553), licenciada em CC-BY 4.0. A base contém HRIRs de quatro HATS, medidas a aproximadamente 1,7 m e com resolução de $2^\circ$ em azimute e elevação, distribuídas em formato SOFA. A análise principal usará as versões curtas e três modelos:

- `BKwHA_s.sofa`: Brüel & Kjær Type 4128C, com canais intra-auriculares e seis canais adicionais de um aparelho auditivo BTE;
- `Head_s.sofa`: HEAD acoustics HMS II.2, canais intra-auriculares;
- `KEMAR_s.sofa`: G.R.A.S. KEMAR, canais intra-auriculares.

O DADEC disponível na base será reservado para uma análise opcional. No B&K, a comparação entre uma dupla intra-auricular e uma dupla BTE será feita dentro do mesmo HATS, evitando atribuir à posição dos microfones diferenças causadas pela geometria de outra cabeça. A dupla BTE exata deverá ser escolhida simetricamente a partir dos metadados de canais e permanecer fixa em todas as condições.

As HRIRs descrevem a filtragem introduzida pelo torso, cabeça e orelhas, mas não contêm a resposta de uma sala. Portanto, no núcleo experimental elas substituem as BRIRs próprias como renderizador espacial e não são convolvidas em cascata com elas. Para cada fonte seca $s_s[n]$, HATS $m$, configuração de receptor $c$, ouvido $e$ e direção relativa $\varphi$, a imagem acústica será

$$
x_{s,e}^{(m,c,\varphi)}[n]
=\left(h_{e}^{(m,c,\varphi)}*s_s\right)[n].
$$

A análise principal será limitada ao plano horizontal. Seu fator espacial primário será a posição das fontes e, em particular, sua separação angular. O núcleo mínimo usará pares simétricos em $(-15^\circ,+15^\circ)$, $(-30^\circ,+30^\circ)$ e $(-45^\circ,+45^\circ)$, correspondentes a separações de $30^\circ$, $60^\circ$ e $90^\circ$. O yaw relativo poderá ser percorrido na resolução nativa de $2^\circ$ da base. Pares assimétricos e separações adicionais poderão ser acrescentados somente após o núcleo estar congelado.

O manifesto deverá preservar os dois azimutes absolutos, a separação circular, o yaw da cabeça, as direções relativas resultantes, o HATS, a configuração de microfone e os índices SOFA usados. A análise deverá testar explicitamente a interação `sigma × separação angular`, em vez de procurar um único sigma universal.

Os três HATS constituem uma verificação de generalização do resultado espacial, enquanto a comparação B&K intra-auricular versus B&K BTE isola o efeito da posição dos microfones. HATS e configurações de microfone não substituem a unidade independente de fala no cálculo dos intervalos de confiança; os resultados devem permanecer agrupados por par de fala e estratificados por receptor.

As BRIRs medidas no trabalho SOBRAC serão mantidas como conjunto secundário de continuidade, permitindo verificar se tendências observadas com HRIRs anecoicas permanecem na sala original. Resultados da MMHR-HRIR e das BRIRs próprias devem ser apresentados separadamente, pois representam, respectivamente, propagação anecoica padronizada e uma condição de sala específica.

## 4.3. Blocos de avaliação

**P0 — Núcleo obrigatório (primeiro):**

- Piloto de continuidade com fontes A e B em $\pm 30^\circ$ e yaw inicial de $0^\circ$; depois executar a grade espacial MMHR-HRIR congelada no manifesto.
- Executar as três separações principais em HEAD, KEMAR, B&K intra-auricular e B&K BTE, mantendo exatamente as mesmas cenas entre receptores e separadores.
- Subconjunto rápido de 10 pares do EARS para depurar; depois os 100 pares EARS definidos no manifesto congelado.
- Offset nominal entre fontes de 0 dB, definido pelos níveis de fala ativa antes das respostas binaurais; reportar o SIR resultante nas imagens acústicas de cada orelha e não alterar amplitudes depois da convolução sem atualizar o *ground truth*.
- $N=256,H=128$, e apenas se houver problema, repetir com $N=512,H=128$.
- Ganhos da SOBRAC (ex.: $\sigma=30^\circ$, $B_{max}=10$ dB), com controle estático inicialmente.

**P1 — Extensão curta de robustez (se P0 funcionar):**

- Yaw estático $-30^\circ,0^\circ,+30^\circ$ (ou 5 posições da grade medida).
- SIRs de entrada $-10,0,+10$ dB.
- **Uma** trajetória já utilizada no Experimento IV/V, por exemplo $60^\circ/\mathrm{s}$, sem reimplementar o modelo dinâmico se não for necessário.
- Com/sem suavização temporal da máscara, apenas se essa comparação explicar artefatos observáveis.

**P2 — Opcional e NÃO bloqueante:** uma gravação de mistura real simultânea com os dois alto-falantes fixos, apenas para *sanity check* de simulação por BRIR. Não refazer campanha acústica; não criar teste subjetivo ou nova geometria.

## 4.4. Condições para comparação causal e justa

Definir a mesma cena, orientação, sinais, ganhos e parâmetros de referência para as condições:

| Código | Estimativa de cada objeto | O que isola |
|:--|:--|:--|
| `UNPROC` | reforço nulo: $g_A=g_B=1$ | desempenho sem AAR |
| `ORACLE0` | $\hat x_{s,e}[n]=x_{s,e}[n]$ | limite teórico **sem** atraso |
| `ORACLED` | $\hat x_{s,e}[n]=x_{s,e}[n-D]$ | dano de atraso puro, **mesmo** $D$ do separador |
| `TFMASK` | saídas do separador causal, com atraso real de WOLA | atraso + vazamento + supressão + artefatos |

**Não comparar `TFMASK` somente com `ORACLE0` e chamar a diferença de "erro de separação".** A comparação correta para efeito isolado do separador é `TFMASK - ORACLED` com $D$ igual, e para latência pura é `ORACLED - ORACLE0`. Para testar outras latências artificiais, **acrescentar o mesmo atraso adicional** tanto ao `ORACLED` quanto ao `TFMASK`.

No processamento `TFMASK`, a entrada continua sendo a mistura sem atraso $x_L,x_R$; a saída do separador já é atrasada pelo WOLA. A lei (1) soma essa estimativa ao campo acústico **original**, sem alinhamento digital que elimine o efeito físico estudado.

**Cuidado com os zeros de inicialização/cauda:** usar avaliação em trechos comuns e indicar qualquer truncamento no cálculo. Não atribuir a zeros artificiais do *warm-up* a degradação de áudio.

## 4.5. Matriz enxuta executável

| Fase | Pares | Yaw | SIR | N | Condições |
|:--|--:|:--|:--|:--|:--|
| Smoke | 10 | 0° | 0 dB | 256 | `UNPROC`, `ORACLE0`, `ORACLED`, `TFMASK` |
| P0 principal | 100 | 0° | 0 dB | 256 | mesmas quatro |
| P0 espacial MMHR | 100 | $\pm15^\circ$, $\pm30^\circ$, $\pm45^\circ$ | 0 dB | 256 | mesmas quatro, três HATS e BTE |
| P1 espacial | 100 | −30°, 0°, +30° | 0 dB | 256 | mesmas quatro |
| P1 robustez | 100 | 0° | −10, 0, +10 dB | 256 | mesmas quatro |
| P1 latência | 100 | 0° | 0 dB | 512 | comparar com N=256 |
| P1 dinâmica | 100 | trajetória de yaw original | 0 dB | 256 | mesmas quatro |

P1 deve ser reduzido conforme recursos/tempo. A hipótese principal pode ser testada com **P0 apenas**, mas P1 espacial ou dinâmica fortalece a ligação com o AAR por orientação.

# 5. Métricas — separador, cadeia AAR e custo

## 5.1. Aproveitar a disponibilidade de ground truth por fonte

Para cada ouvido, a mistura é $x_e=x_{A,e}+x_{B,e}$. O mascaramento é não linear em $x$ porque a máscara depende da mistura. Porém, **condicionado à máscara já estimada**, a síntese com máscara fixa é linear:

$$
 \hat x_{A,e}=\mathcal T_{M_A}(x_{A,e})+\mathcal T_{M_A}(x_{B,e})
 = t_{A,e}+i_{A,e}.\tag{10}
$$

$t_{A,e}$ é o alvo preservado e $i_{A,e}$ é interferência vazada. Para computá-los, reprocessar as **duas imagens de fonte isoladas com as mesmas máscaras armazenadas da mistura**, os mesmos estados WOLA e mesma origem temporal. Não rodar um estimador de máscaras separado em cada fonte limpa, pois isso altera o operador.

Calcular de forma análoga $t_{B,e},i_{B,e}$. Conferir numericamente:

$$
 \|\hat x_{A,e}-(t_{A,e}+i_{A,e})\|_2\approx0.\tag{11}
$$

## 5.2. Métricas obrigatórias do separador

A. **SIR da estimativa A**, para sinal e canal $e$:

$$
 \mathrm{SIR}_{A,e}=10\log_{10}\frac{\|t_{A,e}\|_2^2+\epsilon}
 {\|i_{A,e}\|_2^2+\epsilon}.\tag{12}
$$

B. **Retenção energética do alvo**:

$$
 R_{A,e}=10\log_{10}\frac{\|t_{A,e}\|_2^2+\epsilon}
 {\|x_{A,e}[\cdot-D]\|_2^2+\epsilon}.\tag{13}
$$

Valores negativos indicam atenuação média do alvo pela máscara. Não tratá-la como *erro perceptual* por si só.

C. **Erro de reconstrução da contribuição de alvo** com o mesmo alinhamento $D$:

$$
 \mathrm{SRE}_{A,e}=10\log_{10}\frac{\|x_{A,e}[\cdot-D]\|_2^2+\epsilon}
 {\|t_{A,e}-x_{A,e}[\cdot-D]\|_2^2+\epsilon}.\tag{14}
$$

D. **SI-SDR de fonte estimada** contra imagem alvo atrasada, por ouvido e agregado como distribuição (não só média). SI-SDR é informativo, mas pode ignorar diferenças globais de escala; usar junto com retenção e SRE. Definir o tratamento de silêncio, zeros e energia mínima. Para SI-SDR e SRE, alinhar **apenas** o atraso nominal conhecido da implementação no relatório do *separador*, nunca mudar a fase física no sinal que entra no AAR.

E. **L/R e pistas espaciais (P1):** diferença de ILD espectral entre estimativa A e imagem limpa A em bandas energéticas; IPD com diferença circular ponderada pela energia. Não usar ILD/IPD em bins de energia nula. Não reivindicar "binauralidade perfeita" por máscara comum. IACC/ITD globais são opcionais, não bloqueantes.

## 5.3. Métricas do AAR — resultado principal do handoff

A decomposição da saída é:

$$
 y_e[n]=y_{A,e}[n]+y_{B,e}[n],\qquad
 y_{j,e}[n]=x_{j,e}[n]+\sum_{s\in\{A,B\}}(g_s[n]-1)\,\hat x_{s\leftarrow j,e}[n].\tag{15}
$$

$\hat x_{s\leftarrow j,e}$ é a contribuição da fonte verdadeira $j$ na estimativa do objeto $s$, obtida com as máscaras da mistura armazenadas. A fórmula é válida mesmo com ganho variando no tempo, contanto que máscaras, estados e índices temporais sejam idênticos aos do processamento da mistura.

Definir:

$$
 \mathrm{TIR}_e(y)=10\log_{10}\frac{\|y_{A,e}\|_2^2+\epsilon}{\|y_{B,e}\|_2^2+\epsilon},\qquad
 \Delta\mathrm{TIR}_e=\mathrm{TIR}_e(y)-\mathrm{TIR}_e(x).\tag{16}
$$

Avaliar ambos os alvos trocando A/B e os dois canais. Não confundir TIR com inteligibilidade ou qualidade perceptual. Principal decomposição de desempenho:

$$
 L_{\mathrm{delay}}=\Delta\mathrm{TIR}(\mathrm{ORACLE0})-\Delta\mathrm{TIR}(\mathrm{ORACLED}),\tag{17}
$$

$$
 L_{\mathrm{sep}\mid D}=\Delta\mathrm{TIR}(\mathrm{ORACLED})-\Delta\mathrm{TIR}(\mathrm{TFMASK}).\tag{18}
$$

Essas diferenças são **contrastes operacionais** de uma métrica, não parcelas energéticas rigorosamente aditivas nem causalidade estatística isolada; podem ser negativas em casos específicos. Sua soma algébrica reproduz a diferença entre oráculo sem atraso e TFMASK, com os mesmos ganhos e condições.

**Inteligibilidade do sistema:** usar *better-ear* HASPI como métrica principal de inteligibilidade quando o perfil auditivo estiver predefinido. Calcular HASPI separadamente nos dois ouvidos e selecionar o maior valor para cada cena. O protocolo deve congelar antes dos testes o audiograma ou o pequeno conjunto de audiogramas representativos e reportar resultados separadamente por perfil; sem perda auditiva simulada, o resultado deve ser descrito como condição de audição normal, não como benefício previsto para usuários de aparelhos auditivos.

STOI ou ESTOI permanecerá como métrica secundária, permitindo continuidade com a SOBRAC e comparação com literatura de realce. Para HASPI e STOI/ESTOI, a referência deve ser a imagem acústica isolada da fala-alvo no mesmo ouvido, derivada da mesma HRIR/BRIR e no mesmo referencial temporal. O sinal avaliado será a saída completa `UNPROC`, `ORACLE0`, `ORACLED` ou processada pelo separador. Comparar uma saída processada diretamente com `ORACLE0` mede semelhança com uma mistura idealmente reforçada e **não** constitui uma medida válida de inteligibilidade da fala-alvo. O atraso físico do reforço não deve ser removido por alinhamento independente de cada condição.

HASPI, STOI e ESTOI não substituem as métricas técnicas do separador. SIR, retenção do alvo, distorção/SI-SDR e atraso explicam o mecanismo da degradação; as métricas de inteligibilidade medem sua consequência na saída AAR.

**Escala e potência:** reportar pico máximo, RMS e eventuais amostras que ultrapassem a faixa normalizada da saída em ponto flutuante. Para análise física, manter ganhos originais; para WAV de demonstração, normalizar com metadado separado e nunca usar esse WAV normalizado para as métricas científicas.

## 5.4. Benchmark computacional

Medir CPU (modelo e número de threads), SO, implementação FFT, modo NumPy/SciPy e versões, fs/N/H, warm-up, tempo por bloco (p50/p95/p99 e máximo), throughput, memória de estado e atraso amostral observado. Período para H=128, fs=48 kHz: 2,667 ms. `p99 < 2,667 ms` **não garante** tempo real; indica apenas viabilidade computacional no computador testado em carga controlada. Idealmente reservar margem substancial e medir execuções com execução concorrente do módulo AAR.

# 6. Ensaios de verificação antes de usar resultados científicos

| ID | Teste de software/método | Critério objetivo |
|:--|:--|:--|
| T01 | WOLA com máscara unitária | Recuperar entrada após atraso $D$, desprezando bordas e floating point |
| T02 | Complementaridade | $\hat x_A+\hat x_B=\operatorname{delay}_D(x)$ dentro da tolerância |
| T03 | Ausência de look-ahead | Alterar o sinal futuro não altera saídas já emitidas |
| T04 | Alinhamento temporal | Pulso na entrada emerge no índice esperado $D$, sem deslocamento oculto |
| T05 | Silêncio/baixo nível | Nenhum NaN/Inf, máscaras definidas, saída finita |
| T06 | Permutação A/B | Trocar rótulos de protótipos troca objetos; soma permanece igual |
| T07 | Recuperação de decomposição | $\hat x_{s}=\hat x_{s\leftarrow A}+\hat x_{s\leftarrow B}$ |
| T08 | Realce nulo | $g_A=g_B=1$ dá $y=x$, independente do separador |
| T09 | Oráculo instantâneo | $D=0,\hat x_s=x_s$ dá $y=g_Ax_A+g_Bx_B$ |
| T10 | Oráculo atrasado | $\hat x_s=x_s[n-D]$ produz degradação de fase observável sem erros de separação |
| T11 | Isolamento de splits | calibração só em rep. 1, avaliação só em rep. 2 |
| T12 | Reprodução da SOBRAC | mesmas condições de Exp V sintético reproduzem resultados anteriores dentro da tolerância |

**T01–T06, T07 (decomposição isolada do separador), T08 e T09 têm testes auxiliares no pacote. T10–T12 e a validação da integração real com dados SOBRAC ainda devem ser realizados**, e não devem ser declarados como feitos antes de rodar com os dados reais.

# 7. Plano analítico, estatístico e visual

A unidade principal de reamostragem para intervalos de confiança é **o par de fala** (n=100). Direções próximas da MMHR-HRIR, os dois ouvidos e as configurações de receptor são condições relacionadas; não somá-las como experimentos independentes. Usar bootstrap pareado por par de fala para contrastes entre cada `PROC-X` e seu oráculo correspondente, preservando HATS, configuração de microfone, alvo, separação angular, yaw e ouvido dentro de cada reamostragem. Reportar mediana, percentis 5/95 e IC 95% do contraste médio ou mediano predefinido. Descrever a amostra como 100 pares, não como milhares de observações acústicas independentes.

**Figura central recomendada:** para cada separação angular, comparar `UNPROC`, `ORACLE0`, `ORACLED` e cada separador com $\Delta\mathrm{TIR}$ e *better-ear* HASPI. STOI/ESTOI pode aparecer em tabela suplementar ou análise de sensibilidade. Mostrar ICs por par de fala e estratificar o resultado principal por receptor.

**Figura 2:** gráfico de $L_{\mathrm{delay}}$ e $L_{\mathrm{sep}\mid D}$ com os dois N (ou apenas um se o tempo não permitir). Não converter essas diferenças em percentuais físicos.

**Tabela técnica:** qualidade da separação (SIR, retenção, SRE/SI-SDR), $D$ medido, custo p95/p99, por separador e geometria. Manter 2–3 figuras principais, priorizando o envelope espacial e os requisitos dos separadores.

Os resultados podem ser desfavoráveis; a conclusão editorial adequada é a identificação de requisitos e limitações de um separador realizável, e não uma alegação genérica de melhoria em todas as condições.

# 8. Riscos críticos e decisões de contingência

**R1 — Falta de separabilidade com N=256.** Resolução em frequência $\Delta f=f_s/N=187{,}5$ Hz; IPD instável em alguns bins, ILD pouco discriminante em baixas frequências e reverberação. Testar N=512 com $\Delta f=93{,}75$ Hz, sem ampliar contexto arbitrariamente. Se o erro persistir, não treinar redes: documentar limite do método simples.

**R2 — Calibração espacial frágil.** Usar as versões curtas da MMHR-HRIR e confirmar ILD/IPD por frequência, especialmente nos canais BTE e em separações pequenas. Para a condição secundária com BRIRs próprias, usar uma porção inicial consistente para evitar que reverberação e nulos espectrais dominem os protótipos. Fixar o método antes de inspecionar os resultados do teste.

**R3 — Dependência do yaw.** Os protótipos estão indexados pela orientação controlada do benchmark. Usar a mesma trajetória e o mesmo referencial temporal em todas as condições. Atraso artificial do controle, quando estudado como análise secundária, deve permanecer separado do atraso produzido pelo separador.

**R4 — Confusão da latência com distorção.** Cada FFT/WOLA causal tem atraso. Comparar sempre com oráculo atrasado; não fazer *time-shift* da estimativa antes da equação AAR.

**R5 — Máscara complementar não gera dois canais físicos separados independentes.** A propriedade de soma perfeita não é evidência de separação; o método tem interferência residual quando a fala ocupa os mesmos bins. Avaliar sob essa limitação.

**R6 — Viabilidade auditiva distribuída.** A configuração teste assume acesso síncrono aos dois microfones em um processador. Não reivindicar implementação real no Tiresias sem demonstrar transporte interaural e energia.

**R7 — Figura "boa" após tuning nos dados de teste.** Não escolher temperatura, piso e bandas olhando os 100 pares usados no resultado principal. Fixar parâmetros no piloto separado, ou usar somente os protótipos de calibração, e declarar qual conjunto foi utilizado.

**R8 — Métrica objetiva com referência errada.** HASPI e STOI/ESTOI exigem fala-alvo limpa, condição auditiva e referência temporal documentadas. Não usar `ORACLE0` como referência de inteligibilidade. Caso as métricas sejam inconclusivas ou discordem, reportar a divergência juntamente com TIR e métricas técnicas, sem escolher retrospectivamente apenas a mais favorável.

**R9 — Novidade insuficiente.** A originalidade não estará no mascaramento ILD/IPD, mas na sua integração a um benchmark AAR físico já existente e na comparação controlada entre erro sintético, erro empírico e atraso. Evitar título ou resumo centrado em "novo separador".

# 9. Cronograma com critérios de corte

| Data | Entrega concreta | Critério de avanço |
|:--|:--|:--|
| 09–10/11 | Localizar dados/código; confirmar metadados e shapes; reproduzir uma cena | Fala A+B e BRIRs por ouvido alinhadas |
| 11–12/11 | Calibração espacial; WOLA causal; testes T01–T06 | Sem bug de janela, tempo, canais ou complemento |
| 13–14/11 | 10 pares, um yaw, um N; obter tabela separador | Resultados finitos e audíveis; qualidade não precisa ser positiva |
| 15–16/11 | Integrar à equação AAR e oráculos; validar T07–T10 | **Gate:** só continuar se a comparação for coerente |
| 17–19/11 | 100 pares; contraste pareado; P1 curto (yaw ou N) | Duas figuras e tabela estáveis |
| 20–23/11 | Revisar V-B e discussão; opcional P1 extra | Resultados e código congelados até 23/11 |
| 24–27/11 | Manuscrito JAES + revisão cruzada dos coautores | Métodos reproduzíveis e contribuição delimitada |
| 28–29/11 | Revisão final técnica, ética editorial e formatação | Arquivos e declarações conferidos |
| 30/11 | Envio no Editorial Manager (categoria da Special Issue) | Submissão sem alegação adicional não validada |

**Corte 1 (12/11):** se WOLA/tempo não passa, corrigir antes de rodar o corpus.  
**Corte 2 (16/11):** se não há decomposição coerente de erro AAR, retirar V-B da submissão, sem substituir por resultados simulados reetiquetados.  
**Corte 3 (23/11):** nenhum experimento novo após congelamento dos resultados, salvo correção de erro científico.

# 10. Mudanças concretas no manuscrito

**Resumo:** manter referência ao benchmark de cinco experimentos; mencionar que um separador binaural causal de baixa complexidade foi avaliado adicionalmente **somente se os dados forem realmente produzidos**. Reportar números novos apenas após fechamento das tabelas. Se a extensão for negativa, explicitar limites identificados.

**Introdução/contribuições:** acrescentar uma sub-contribuição: *empirical validation of the source-estimation impairment model using a causal, spatially calibrated binaural time-frequency masking baseline*. Não acrescentar um sexto eixo experimental independente nem reescrever a motivação inteira em torno de source separation.

**Seção 2:** manter equações (1)–(4) existentes; inserir breve descrição do separador como gerador de $\hat x_s$, sem substituir o modelo geral por uma máscara TF.

**Métodos 3:** incluir subseção de V-B com STFT causal, calibração de BRIR, parâmetros e definições de atraso/erro. Esclarecer calibração repetição 1 vs avaliação repetição 2.

**Resultados 4:** organizar os resultados por separação angular e separador, com comparação contra `UNPROC`, `ORACLE0` e `ORACLED`. Reportar *better-ear* HASPI como medida principal de inteligibilidade, STOI/ESTOI como secundária e métricas técnicas do separador separadamente.

**Discussão 5:** distinguir o limite ideal, separadores realizáveis em software e implantação futura em hardware. Discutir quais requisitos de atraso e vazamento permanecem estáveis entre separações angulares e receptores. IMU/BLE deve aparecer apenas na referência ao trabalho SOBRAC.

**Histórico de publicação:** citar a versão SOBRAC no texto/carta conforme a política editorial aplicável, identificar material reutilizado e apontar especificamente a contribuição nova. A regra de “30% new material” do CfP é descrita para versões estendidas dos anais AVARIG2026, **não automaticamente para a SOBRAC**; ainda assim, contribuição substancial e transparência editorial permanecem obrigatórias.

**Categoria de envio:** “Special Issue (Audio for Extended Reality)”, conforme a chamada, não uma escolha genérica de Research Paper ou Engineering Report no sistema.

# 11. Definição de pronto (reprodutibilidade)

Um conjunto de resultados só está pronto para a submissão quando temos:

- `git commit` ou hash de versão; `config.yaml` congelado; versions e seed.
- Manifesto dos 100 pares do EARS, sem sobreposição entre segmentos e com falantes distintos; IDs de falante e enunciado, intervalos, hashes, seed, nível de fala ativa e ganho de normalização.
- Manifesto espacial MMHR-HRIR com versão e hash dos arquivos SOFA, HATS, configuração e canais de microfone, azimutes absolutos, separação angular, yaw, direções relativas e índices SOFA; metadados equivalentes para o conjunto secundário de BRIRs próprias.
- Scripts que produzam as estimativas, os oráculos e as figuras sem edição manual ou cálculo de planilha externo.
- Log de atraso WOLA em amostras e do custo por bloco; WAVs usados apenas em inspeção, não como fonte silenciosamente normalizada de métricas.
- Uma avaliação pareada por par de fala, canais e fontes, e separação entre resultados observados e hipóteses.
- Pelo menos uma conferência manual de quatro a seis áudios, com registro de artefatos perceptíveis e sem extrapolação para resultados com ouvintes.
- Aprovação explícita dos coautores sobre as conclusões revisadas e a relação com a publicação SOBRAC.

# 12. Limitações declaradas de antemão

1. Duas fontes e direções conhecidas, não separação cega geral.
2. O núcleo MMHR-HRIR é anecoico e não representa reverberação nem mudança de sala; as BRIRs próprias cobrem apenas uma sala e uma geometria física de $60^\circ$.
3. Três HATS padronizados e uma configuração BTE permitem avaliar dependência do receptor, mas não representam a variabilidade anatômica de usuários reais ou de modelos comerciais de aparelho auditivo.
4. Estimação offline **em modo causal de streaming**, sem garantia de tempo real embarcado nem medição física de latência total.
5. O yaw é uma variável controlada e idealizada; erros de rastreamento reais ficam fora do escopo desta extensão.
6. Nenhuma prova de benefício subjetivo em pessoas com perda auditiva.
7. Uma máscara compartilhada L/R não recupera por definição as pistas espaciais de fontes independentes.

# 13. Referências e bases documentais

**Documentos fornecidos:**

- `SOBRAC2026_AAR_paper_original.pdf` (cópia em `docs/referencias/`), especialmente pp. 3–11 (modelo, protocolo e resultados).
- `JAES_CfP_Audio_Extended_Reality.pdf` (cópia em `docs/referencias/`), p. 1, prazo 30/11/2026.

**Literatura verificada:**

1. Roman, N.; Wang, D.; Brown, G. J. (2003). “Speech segregation based on sound localization.” *JASA* 114(4), 2236–2252. DOI: `10.1121/1.1610463`. https://pubmed.ncbi.nlm.nih.gov/14587621/
2. Yılmaz, Ö.; Rickard, S. (2004). “Blind separation of speech mixtures via time-frequency masking.” *IEEE Transactions on Signal Processing* 52(7), 1830–1847. DOI: `10.1109/TSP.2004.828896`. https://doi.org/10.1109/TSP.2004.828896
3. Taal, C. H.; Hendriks, R. C.; Heusdens, R.; Jensen, J. (2011). “An Algorithm for Intelligibility Prediction of Time–Frequency Weighted Noisy Speech.” *IEEE TASLP* 19(7), 2125–2136. DOI: `10.1109/TASL.2011.2114881`. https://doi.org/10.1109/TASL.2011.2114881
4. Le Roux, J.; Wisdom, S.; Erdogan, H.; Hershey, J. R. (2019). “SDR — Half-Baked or Well Done?” *ICASSP*. DOI: `10.1109/ICASSP.2019.8683855`. https://doi.org/10.1109/ICASSP.2019.8683855
5. AES, “Journal Author Guidelines.” https://aes.org/publications/journal-author-guidelines/
6. AES, “Special issues.” https://aes.org/publications/journal/special-issues/
7. Thiemann, J.; van de Par, S. (2019). “A multiple model high-resolution head-related impulse response database for aided and unaided ears.” *EURASIP Journal on Advances in Signal Processing*, 2019:9. DOI: `10.1186/s13634-019-0604-x`. Dataset: https://doi.org/10.5281/zenodo.2582553
8. Richter, J. et al. (2024). “EARS: An Anechoic Fullband Speech Dataset Benchmarked for Speech Enhancement and Dereverberation.” *Interspeech 2024*. https://github.com/facebookresearch/ears_dataset
9. Kates, J. M.; Arehart, K. H. (2014). “The Hearing-Aid Speech Perception Index (HASPI).” *Speech Communication*, 65, 75–93. DOI: `10.1016/j.specom.2014.06.002`.
10. Clarity Project. “CEC2 evaluation recipe and better-ear HASPI.” https://claritychallenge.org/clarity/recipes/cec2/README.html

**Regra bibliográfica:** referências 1–4 apoiam famílias metodológicas/métricas; referências 7–8 documentam os dois corpora principais. Nenhuma fornece os resultados numéricos da nossa implementação, ainda inexistentes.
