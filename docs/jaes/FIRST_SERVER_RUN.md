# Primeiro piloto EARS/MMHR-HRIR na RTX 3060

Este piloto prepara uma cena de duas falas e executa `UNPROC` (mistura direta)
e `ORACLE0` (estimativas ideais com atraso zero). Ele valida dados, geometria,
orientação de canais, superposição e integração com a fila existente. **Não**
estima separadores, não usa CUDA, não é uma coorte nem fornece evidência de
inteligibilidade ou benefício perceptual. O smoke CUDA separado verifica o
ambiente GPU, não o tempo de inferência de um separador.

## Organização dos repositórios

- `tiresias_aar_benchmark`, branch `codex/jaes-work`: contrato e código comum de
  cenas, atenção, oráculos e comparação final. `main` ainda contém o estudo
  SOBRAC; este branch ainda não tinha pipeline executável quando o piloto foi
  proposto. Não execute o código `experiment_05.py` de `main` como JAES novo.
- `external/jaes-special-issue-nov26`: submódulo fixado em um commit antigo do
  repositório de separadores. Não use `git submodule update --remote` durante
  avaliação; uma atualização do ponteiro precisa de revisão e novo commit.
- `mestrado-eesc`: pesquisa mais ampla e origem histórica dos notebooks.
  `jaes_causal_separation` e `cec2_benchmark` são cópias do mesmo pacote CEC2.
  O branch `research/cec2-pilot-audit-2026-11-24` contém notebooks EARS mais
  novos que o snapshot do submódulo; migrá-los com proveniência e revisar os
  critérios A/B antes de incluí-los na comparação final.
- `D:\brian\Python\GpuQueue`: única fila operacional. O código
  `infra/jaes_jobs.py` no submódulo é um protótipo alternativo e **não deve**
  receber outra tarefa agendada ou configuração do Telegram.

## Preparação na RTX (PowerShell via SSH/VS Code)

O host já possui Tailscale, OpenSSH, o bot e a tarefa `GpuQueueWorker_certo`.
Não reinstale esses serviços. Confirme conta, arquivos e tarefa:


```powershell
whoami
Test-Path 'F:\EARS\p001'
Test-Path 'F:\EARS\p002'
Test-Path 'F:\MMHR-HRIR\KEMAR_s.sofa'
Get-ScheduledTask -TaskName 'GpuQueueWorker_certo' | Select-Object TaskName,State
```

Use um diretório separado no `D:` para os repositórios e saídas. O GitHub App
atual não tem permissão de escrita no repositório conjunto; os arquivos deste
piloto são entregues num patch para revisão e aplicação no branch existente
`codex/jaes-work`.
Para um clone novo:

```powershell
$root = 'D:\brian\Python\jaes'
New-Item -ItemType Directory -Force $root | Out-Null
git clone --branch codex/jaes-work --recurse-submodules `
  https://github.com/joaocolombari/tiresias_aar_benchmark.git `
  "$root\tiresias_aar_benchmark"
$repo = "$root\tiresias_aar_benchmark"
git -C $repo branch --show-current   # deve ser codex/jaes-work
git -C $repo apply --check "$HOME\jaes-oracle-pilot.patch"
git -C $repo apply "$HOME\jaes-oracle-pilot.patch"
git -C $repo status --short
```

Se a pasta já existe, entre nela e confira `git status` antes de atualizar
ou trocar para `codex/jaes-work`; não descarte alterações locais. Depois dos
testes, faça um commit nesse branch antes de gerar resultados que serão
comparados. Instale
dependências do piloto num
ambiente isolado (Python 3.10+); saídas ficam fora do clone:

```powershell
py -3 -m venv "$root\pilot-venv"
$pilotPython = "$root\pilot-venv\Scripts\python.exe"
& $pilotPython -m pip install -r "$repo\requirements-jaes-pilot.txt"
& $pilotPython -m unittest discover -s "$repo\tests" -p 'test_jaes_oracle_pilot.py' -v
git -C $repo add scripts/jaes_oracle_pilot.py scripts/jaes_gpu_smoke.py `
  tests/test_jaes_oracle_pilot.py requirements-jaes-pilot.txt docs/jaes/FIRST_SERVER_RUN.md
git -C $repo commit -m 'Add one-scene JAES oracle pilot'
git -C $repo rev-parse HEAD
# Se você tiver permissão de push no repositório conjunto:
git -C $repo push origin codex/jaes-work
```

O submódulo é uma referência de commit, não uma pasta copiada. Após revisar e
integrar as mudanças do repositório de separadores em sua `main`, atualize o
ponteiro no **repositório pai** e faça um commit separado:

```powershell
$sub = "$repo\external\jaes-special-issue-nov26"
git -C $sub status --short
git -C $sub fetch origin main
git -C $sub checkout --detach origin/main
git -C $sub rev-parse HEAD
git -C $repo add external/jaes-special-issue-nov26
git -C $repo commit -m 'Pin reviewed JAES separator revision'
git -C $repo push origin codex/jaes-work
```

Confira que `git -C $sub status --short` estava vazio antes do checkout e
revise o diff do ponteiro antes do commit. Esse passo não move arquivos entre
os repositórios e não altera o código do pipeline comum.

O teste de CUDA usa um Python que já tenha PyTorch com CUDA instalado. Confira
qual é esse executável antes de enfileirá-lo. Por exemplo:

```powershell
$cudaPython = 'D:\brian\Python\.venv\Scripts\python.exe'
& $cudaPython -c 'import torch; print(torch.__version__, torch.cuda.is_available())'
```

Se o resultado for `False` ou o import falhar, prepare um ambiente PyTorch
compatível antes do smoke. Nunca conclua que o piloto científico usou GPU só
porque um smoke CUDA passou.

## Enfileirar com a fila já ativa

```powershell
$queue = 'D:\brian\Python\GpuQueue'
$queuePython = "$queue\.venv\Scripts\python.exe"
& $queuePython "$queue\gpuqueue.py" submit --name jaes-gpu-smoke `
  --python $cudaPython "$repo\scripts\jaes_gpu_smoke.py"
& $queuePython "$queue\gpuqueue.py" status
```

Um job `completed` de saída 0 deve registrar `device: cuda:0` no log e enviar
mensagens Telegram de início e conclusão para o chat configurado na GpuQueue.
Agora execute **uma única cena pré-fixada** (p001/p002, ±30°, KEMAR a 1,7 m):

```powershell
New-Item -ItemType Directory -Force "$root\runs" | Out-Null
& $queuePython "$queue\gpuqueue.py" submit --name jaes-oracle-p001-p002 `
  --python $pilotPython "$repo\scripts\jaes_oracle_pilot.py" -- `
  --ears-root 'F:\EARS' --sofa 'F:\MMHR-HRIR\KEMAR_s.sofa' `
  --output "$root\runs\oracle-p001-p002-001"
& $queuePython "$queue\gpuqueue.py" status
```

Não execute `worker --once`: a tarefa agendada já mantém o worker vivo. Use o
ID retornado pelo `submit` em `show ID` para achar o log exato. A pasta de
saída deve conter `source_A.wav`, `source_B.wav`, `direct.wav`, `oracle0.wav`
e `result.json`. O programa recusa sobrescrever uma pasta existente. O
`result.json` registra hashes dos WAVs de entrada e do SOFA, posições,
receptores, delays relativos e ganho por fonte. Registre também o commit:

```powershell
git -C $repo rev-parse HEAD
& $queuePython "$queue\gpuqueue.py" show ID
Get-Content "$root\runs\oracle-p001-p002-001\result.json"
```

O teste numérico de sanidade é `oracle0_delta_TIR_dB_LR` próximo a
`20*log10(gain_A/gain_B)` nos dois ouvidos; isso decorre da definição do
oráculo para uma única cena. Falha em carregar HRIR, MD5 ou trecho de fala
encerra o job com erro e deve ser investigada sem trocar arquivos até
identificar a causa. O arquivo SOFA esperado tem MD5
`6ebef4950764f0e6c4bde77a6fbd5fd4`.

## Próximo gate científico

Depois da cena oracular: congelar manifests disjuntos por falante, verificar
os canais de microfone BTE escolhidos no MMHR-HRIR, implementar consumo de
`estimate_A.wav`, `estimate_B.wav`, `result.json` com atraso nativo, e testar
uma condição `PROC-X` pareada com `ORACLE0`. Não usar máscaras complementares
ou `mixture - estimate_A` como evidência de duas estimativas independentes.
Os WAVs desta etapa são respostas virtuais de KEMAR L/R; a seleção futura de
microfones BTE exige uma definição explícita da transformação para a saída
audível. O resumo para artigo só começa após critérios de coorte, atraso,
métricas e falhas congelados no plano de pesquisa.
