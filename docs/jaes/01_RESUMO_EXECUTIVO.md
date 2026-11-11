# Handoff ao João — extensão controlada do artigo SOBRAC para JAES

**Data de preparação:** 09/11/2026  
**Prazo da Special Issue:** 30/11/2026  
**Objeto:** *Augmented Auditory Reality for Noise Reduction in Hearing Aids* (SOBRAC XXXI, 2026)  
**Status:** proposta técnica / plano de execução; **não** representa experimentos concluídos.

## Decisão proposta

**Concentrar a extensão JAES nas especificações dos separadores e no desempenho do sistema AAR.** A caracterização de IMU, BLE, deriva e jitter não será repetida; ela será atribuída ao artigo SOBRAC. A orientação passa a ser uma variável conhecida do benchmark. A contribuição nova combina múltiplas geometrias da MMHR-HRIR com erros efetivamente produzidos por separadores causais.

O conjunto final de separadores será congelado após a avaliação conduzida por Brian. O mascaramento tempo-frequência binaural por ILD/IPD permanece como *baseline* clássico e interpretável, mas não deve ser apresentado antecipadamente como único método. Todos os métodos receberão as mesmas cenas, geometrias, condições `UNPROC`/`ORACLE0`/`ORACLED` e critérios de avaliação.

## O que a extensão deverá demonstrar

1. Como posição e separação angular entre fontes alteram o benefício do modelo de atenção.
2. Se as conclusões permanecem entre HEAD, KEMAR, B&K intra-auricular e B&K BTE.
3. Como cada separador se comporta em blocos causais e quais níveis de supressão do alvo, vazamento, distorção e atraso produz.
4. Como esses erros alteram a saída AAR em comparação com `UNPROC`, `ORACLE0` e `ORACLED`.
5. Qual especificação de separador é necessária para preservar seletividade e inteligibilidade em cada geometria.

## Pacote experimental mínimo

- **P0:** EARS como fala anecoica principal e MMHR-HRIR com fontes em ±15°, ±30° e ±45°, totalizando separações de 30°, 60° e 90°.
- **P0:** quadro 256 / hop 128 a 48 kHz; alternativa quadro 512 / hop 128 se a qualidade espectral da versão curta for inaceitável.
- **P0:** dois alvos, duas orelhas, três HATS e comparação intra-auricular/BTE no B&K.
- **P0:** condições sem realce, ideal sem atraso, ideal atrasado e separadores selecionados; métricas técnicas do separador, $\Delta$TIR e *better-ear* HASPI, com STOI/ESTOI secundária.
- **P1:** estudo de 2 valores de N; 3 SIRs de entrada (−10, 0, +10 dB); figuras de latência e análise do ganho efetivo.
- **Fora do escopo:** nova avaliação de IMU/BLE, testes subjetivos, hardware embarcado real e afirmações de benefício clínico.

## Critério de decisão até 16/11

Prosseguir se o código passar testes de causalidade, reconstrução, latência e coerência da decomposição do erro, e se a integração com o benchmark existente for reproduzível. **Não exigir ganho positivo:** resultados negativos podem informar requisitos de engenharia, contanto que a medição seja válida. Se a implementação não for confiável até 16/11, retirar o experimento adicional do artigo, preservar a versão SOBRAC e não prometer uma avaliação fim a fim com separação real.

## Entregáveis para revisão

- Tabela principal: qualidade de separação, ΔTIR e *better-ear* HASPI, por geometria e separador.
- Figura A: AAR sem realce vs. oráculo sem atraso vs. oráculo atrasado vs. cada `PROC-X`.
- Figura B: decomposição da perda em atraso puro e erro adicional de separação.
- Uma tabela pequena: N/H, atraso algorítmico validado, tempo médio/p95/p99 por bloco em CPU, viabilidade em streaming no computador testado.
- Dois ou três arquivos WAV demonstrativos normalizados somente **para escuta**, nunca para o cálculo físico do TIR.

## Duas decisões que João e equipe precisam tomar

**(1)** A simulação original fornece as imagens acústicas de A e B separadas, além da mistura, com o mesmo referencial temporal? Sem isso não é possível decompor rigorosamente vazamento e distorção no AAR.  
**(2)** Quais separadores formarão o conjunto final `PROC-X`, e quais exigem taxa de amostragem, contexto ou modelo de microfone diferentes?

**Detalhamento técnico, fórmulas, plano de testes e interfaces:** `02_HANDOFF_TECNICO.md`.  
**Código:** `src/binaural_mask.py` é referência funcional da etapa de mascaramento, não integração final com Tiresias.  
**Configuração inicial:** `config/pilot.yaml`.  
**Testes de invariantes:** `tests/test_binaural_mask.py`.
