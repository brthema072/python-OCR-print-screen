# OCR de capturas de tela (Windows, macOS e Linux)

Reconhece o texto de uma captura de tela e publica o resultado no console, no
arquivo de log e/ou na área de transferência. O app fica em segundo plano:
os atalhos colocam a imagem no clipboard, o monitor percebe a mudança, o
Tesseract faz o OCR e o painel permite ajustar o comportamento em tempo real.

O Android ainda não faz parte desta entrega. Veja `todo-list.md` para o
planejamento separado; não há APK nesta versão.

## Atalhos

| Ação | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Abrir/fechar o painel | `Alt + P` | `Cmd + Shift + P` | `Alt + P` |
| Capturar pelo atalho do sistema | `Print Screen` | `Ctrl + Cmd + Shift + 4` | `Print Screen` |
| Abrir o recorte do sistema | `Win + Shift + S` | — | — |
| Abrir o recorte pelo app | `Ctrl + Win + S` | `Ctrl + Cmd + S` | `Ctrl + Alt + S` |

No macOS, o painel usa `Cmd + Shift + P` porque `Option + P` pode produzir o
caractere `π` e impedir a comparação do atalho. O atalho de captura nativo do
macOS precisa incluir `Ctrl` para copiar a seleção em vez de salvar um arquivo.

No Linux, o recorte do sistema varia por desktop. O app tenta
`gnome-screenshot`, `spectacle`, `xfce4-screenshooter`, `maim`/`xclip` e
`grim`/`slurp`/`wl-copy` quando você usa o atalho do próprio app.

## Requisitos

### Usando um pacote pronto

- **Windows 10/11 64 bits:** instalador ou ZIP portátil. O pacote inclui o
  Tesseract, as DLLs e os idiomas `por+eng`; não precisa de Python nem de uma
  instalação separada.
- **macOS:** `.dmg` com o `.app`. O Tesseract e os idiomas vão embutidos.
- **Linux:** AppImage. O Tesseract e os idiomas vão embutidos; para clipboard
  de imagem, instale `wl-clipboard` (Wayland) ou `xclip` (X11). O `xsel` não
  lê imagens; ele só serve para copiar texto no X11.

Os builds atuais não são assinados. No Windows, o SmartScreen pode pedir
confirmação; no macOS, o Gatekeeper pode bloquear um build baixado da internet
até você liberar em **Ajustes do Sistema > Privacidade e Segurança**.

### Rodando pelo código-fonte

- Python 3.10+ (testado com 3.13).
- Tesseract instalado no sistema, com os idiomas de `IDIOMAS_TESSERACT`
  (`por+eng` por padrão).
- `tkinter` para o painel:
  - Windows: vem no Python oficial.
  - macOS: vem no Python da python.org; com Homebrew, pode ser necessário
    instalar `python-tk`.
  - Linux: normalmente `python3-tk`.
- Linux: `xclip` (X11) ou `wl-clipboard` (Wayland) para imagens; `xsel` só
  copia texto no X11.
- macOS: autorize o app em **Acessibilidade** e **Monitoramento de Entrada**
  para que os atalhos globais do `pynput` funcionem.

## Instalação

### Windows

1. Baixe o instalador `OCR-Capturas-<versão>-instalador.exe` e execute.
2. Ou descompacte `OCR-Capturas-<versão>-portable.zip` e rode
   `OCR-Capturas.exe`.
3. O atalho do menu Iniciar abre o painel (`--painel`). O app também pode
   iniciar com o Windows em modo silencioso.

### macOS

1. Abra o `.dmg` e arraste **OCR de Capturas** para **Applications**.
2. Abra o app uma vez. Como ele fica em segundo plano, use
   `Cmd + Shift + P` para mostrar o painel.
3. Em **Ajustes do Sistema > Privacidade e Segurança**, autorize o app em
   **Acessibilidade** e **Monitoramento de Entrada**.
4. Se o macOS bloquear o app, use **Abrir mesmo assim** em Privacidade e
   Segurança. Builds de distribuição precisam de assinatura Developer ID e
   notarização.

### Linux

1. Torne o AppImage executável e abra:

   ```bash
   chmod +x OCR-Capturas-<versão>-x86_64.AppImage
   ./OCR-Capturas-<versão>-x86_64.AppImage
   ```

2. Se necessário, instale as ferramentas de clipboard:

   ```bash
   # X11
   sudo apt install xclip
   # Wayland
   sudo apt install wl-clipboard
   ```

3. O AppImage abre em segundo plano. Use `Print Screen` ou `Alt + P`.

### Código-fonte

```bash
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install -r requirements.txt
# macOS/Linux
.venv/bin/python -m pip install -r requirements.txt

python app.py            # inicia em segundo plano
python app.py --painel   # abre o painel ao iniciar
```

No Windows, instale o Tesseract com
`winget install UB-Mannheim.TesseractOCR`; no macOS, `brew install tesseract`
(e os idiomas desejados); no Linux, instale `tesseract-ocr` e os pacotes de
idioma da distribuição. Se o Tesseract não estiver no `PATH`, defina
`CAMINHO_TESSERACT` em `ocr_captura/configuracao.py`.

## Uso

1. Pressione um atalho de captura. A imagem vai para a área de transferência.
2. O app lê a imagem e executa o Tesseract.
3. O texto aparece no console (código-fonte) ou em `ocr.log` (executável).
4. Conforme o painel, o texto pode substituir a imagem no clipboard e/ou ser
   salvo em `resultados_historico/`.

Com o OCR desligado, a imagem continua no clipboard e nenhum reconhecimento
é executado. Salvar o `.txt` e copiar o texto são opções independentes.

### Painel lateral

O painel tem três interruptores:

- **OCR ativo:** liga/desliga o reconhecimento.
- **Copiar texto:** substitui a imagem pelo texto reconhecido.
- **Salvar histórico:** grava um `.txt` em `resultados_historico/`.

As escolhas são aplicadas imediatamente e gravadas em JSON. O painel também
mostra os atalhos da plataforma e permite encerrar o aplicativo. Se os
atalhos globais não puderem ser registrados, o app abre o painel como
alternativa; no Linux Wayland isso é esperado.

Se o painel for fechado e o atalho não funcionar, execute o app novamente. A
instância que já está aberta recebe um pedido e mostra o painel; nenhuma
segunda cópia fica rodando. O pedido usa um arquivo pequeno na pasta de dados
do usuário, removido quando o app encerra. No macOS, isso também funciona com
`open -n -a "OCR de Capturas" --args --painel`.

## Onde ficam os dados

| Dado | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Preferências | `%APPDATA%\OCR Capturas\preferencias.json` | `~/Library/Application Support/OCR Capturas/preferencias.json` | `$XDG_DATA_HOME/OCR Capturas/preferencias.json` (ou `~/.local/share/...`) |
| Histórico (pacote) | `%APPDATA%\OCR Capturas\resultados_historico\` | `~/Library/Application Support/OCR Capturas/resultados_historico/` | `$XDG_DATA_HOME/OCR Capturas/resultados_historico/` |
| Histórico (código-fonte) | `resultados_historico/` na raiz do projeto | idem | idem |
| Log | `%LOCALAPPDATA%\OCR Capturas\ocr.log` | `~/Library/Logs/OCR Capturas/ocr.log` | `$XDG_STATE_HOME/OCR Capturas/log/ocr.log` |

O histórico do código-fonte fica na raiz do projeto, independentemente do
diretório de onde você chamou `python app.py`. Preferências e histórico não
são apagados ao desinstalar.

## Configurações

As constantes ficam em `ocr_captura/configuracao.py`:

| Constante | Para que serve |
| --- | --- |
| `IDIOMAS_TESSERACT` | Idiomas do Tesseract, por exemplo `por+eng`. |
| `CAMINHO_TESSERACT` | Caminho explícito do executável; vazio usa PATH e caminhos comuns. |
| `ESPERA_CAPTURA_SEGUNDOS` | Tempo máximo para a imagem chegar ao clipboard. |
| `INTERVALO_VERIFICACAO_SEGUNDOS` | Intervalo de polling durante uma captura armada. |
| `OCR_ATIVO`, `COPIAR_RESULTADO`, `SALVAR_RESULTADO` | Valores iniciais; o painel pode alterar em runtime. |
| `PASTA_RESULTADOS` | Nome da pasta de histórico. |
| Constantes de imagem | Ampliação e extração de texto claro sobreposto. |

O monitor não consulta o clipboard o tempo todo. Ele só faz polling enquanto
uma captura está armada, o que reduz o custo no macOS e no Linux.

## Gerando os pacotes

### Windows

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\empacotamento\build.ps1
```

Isso copia o Tesseract e os idiomas para `build/tesseract`, gera o executável
em `dist/OCR-Capturas/`, o ZIP portátil
`dist/OCR-Capturas-<versão>-portable.zip` e o instalador em
`dist/instalador/`. Para pular a instalação de dependências:

```powershell
.\empacotamento\build.ps1 -PularInstalacao -Versao 1.0.1
```

O instalador usa Inno Setup (por usuário, sem admin). O mutex
`OCR-Capturas-SingleInstance` é o mesmo do `instalador.iss`.

### macOS

Requisitos: Xcode Command Line Tools (`otool` e `install_name_tool`),
Tesseract com os idiomas, Python 3.10+ e `hdiutil`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
bash empacotamento/build_macos.sh 1.0.1
```

O script copia o binário e as dylibs do Tesseract para `build/tesseract`,
resolve dependências declaradas como `@rpath` e ajusta os caminhos com
`install_name_tool` para `@loader_path`; depois gera
`dist/OCR-Capturas.app` e `dist/OCR-Capturas-1.0.1.dmg`. O `.app` usa
`LSUIElement` para ficar em segundo plano e recebe assinatura ad-hoc; para
distribuição pública, configure Developer ID e notarização no workflow.

### Linux

Requisitos: Python 3.10+, Tesseract, `ldd`, `appimagetool` e (se quiser o
recorte) `xclip`/`wl-clipboard`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# Coloque o appimagetool no PATH ou em build/appimagetool
bash empacotamento/build_linux.sh 1.0.1
```

O script copia o binário do Tesseract e as bibliotecas compartilhadas
necessárias, roda o PyInstaller, monta um `AppDir` e gera
`dist/OCR-Capturas-1.0.1-x86_64.AppImage`. O AppRun ajusta
`LD_LIBRARY_PATH` e `TESSDATA_PREFIX` para o Tesseract embutido.

## Releases automáticos

`.github/workflows/release.yml` roda em push para `main` e por
`workflow_dispatch`. A versão é `1.0.<run_number>` e a tag `v<versão>`. O
workflow constrói Windows (executável + instalador), macOS Intel e Apple
Silicon (`.dmg`) e Linux (`x86_64.AppImage`), testa as dependências Python e
publica os arquivos com `SHA256SUMS.txt` em uma release. Os modelos dos idiomas
de `IDIOMAS_TESSERACT` (mais `osd`) são baixados de `tessdata_best`, e cada
build valida o Tesseract embutido com `--list-langs`. Se a tag já existir, os
assets são substituídos com `gh release upload --clobber`.

## Testes

```bash
python -m compileall -q app.py ocr_captura
python -m pytest -q
```

Os testes cobrem caminhos por plataforma, parsing de `text/uri-list`,
descoberta do Tesseract, descrições de atalhos, preferências e funções puras
de imagem. Testes manuais de clipboard, atalhos e painel ainda são
necessários em cada sistema.

## Como o código está organizado

```text
app.py                          ponto de entrada e inicialização
ocr_captura/
    configuracao.py             constantes ajustáveis
    caminhos.py                 recursos do pacote e pastas nativas do usuário
    preferencias.py             opções imutáveis + JSON
    painel.py                   painel Tkinter e animação
    imagens.py                  conversão, ampliação e extração de texto claro
    area_transferencia.py       backends Windows/macOS/Linux do clipboard
    ocr.py                      fachada do Tesseract
    atalhos.py                  atalhos globais com pynput
    captura_tela.py             recorte nativo por sistema
    captura.py                  laço principal e publicação do resultado
    instancia.py                instância única (mutex/flock)
empacotamento/                  builds Windows, macOS e Linux
testes/                         pytest
.github/workflows/release.yml   matriz de build e release
```

Contratos principais: `MotorOcr.reconhecer(imagem)`,
`AreaTransferencia.ler_imagem()`, `Atalhos(ao_armar, ao_abrir_painel)`,
`GerenciadorPreferencias.atuais()`, `PainelLateral.alternar()` e
`MonitorCapturas.executar()`.

## Problemas comuns

| Sintoma | O que verificar |
| --- | --- |
| Atalhos não funcionam | macOS: Acessibilidade/Monitoramento de Entrada. Linux: Wayland pode bloquear hooks globais; use o painel ou execute o app novamente para reabri-lo. |
| OCR indisponível | Tesseract no PATH, idiomas instalados e `CAMINHO_TESSERACT`. No pacote, confira `_internal/tesseract/tessdata`. |
| Imagem não chega | Linux: instale `xclip` (X11) ou `wl-clipboard` (Wayland); `xsel` só copia texto. Recorte pelo app depende das ferramentas listadas acima. |
| Painel não abre | Verifique `tkinter` no Python. No macOS, o app pode estar em segundo plano; use `Cmd+Shift+P`. Se o atalho não estiver autorizado, execute o app novamente; no macOS, `open -n -a "OCR de Capturas" --args --painel`. A instância ativa mostra o painel. |
| Gatekeeper/SmartScreen | Builds não assinados: libere manualmente ou assine/notarize para distribuição. |
| Wayland | Hooks globais não são portáveis. O app avisa e abre o painel; se fechá-lo, execute o app novamente. Os atalhos do ambiente continuam funcionando. |
| Cancelar captura | O monitor aguarda até `ESPERA_CAPTURA_SEGUNDOS`; a próxima captura substitui a anterior. |

## Licença do Tesseract

O Tesseract é distribuído sob Apache 2.0. Nos pacotes, a licença fica em
`_internal/tesseract/LICENSE` (Windows/Linux) ou dentro do `.app`; mantenha
esse arquivo ao redistribuir.
