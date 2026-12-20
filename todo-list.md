# Disponibilização da aplicação para Windows, macOS e Linux

## Status

- **Windows, macOS e Linux:** implementação desktop concluída no código e nos
  scripts de build. A validação nativa de macOS e Linux ainda depende de CI ou
  desses sistemas operacionais.
- **Android:** adiado; não faz parte desta entrega.

# Bloqueadores de inicialização

- [x] `ocr_captura/area_transferencia.py` não importa mais `win32clipboard` no
  topo: há backends separados para Windows, macOS e Linux.
- [x] `requirements.txt` usa marcadores de plataforma para `pywin32` e
  `pyobjc-framework-Cocoa`.
- [x] `ocr_captura/instancia.py` usa mutex no Windows e `fcntl.flock` no POSIX;
  `ctypes.WinDLL` só é resolvido no caminho Windows.
- [x] `tkinter` é importado de forma amigável em `app.py`; há instruções para
  `python3-tk` no Linux e `python-tk` no macOS.
- [x] `captura.py` recebe uma fábrica de `Atalhos` por injeção.

# Clipboard e captura

- [x] `AreaTransferencia.sequencia()` tem implementação por backend:
  `GetClipboardSequenceNumber` no Windows, `NSPasteboard.changeCount` no macOS
  e hash no Linux.
- [x] O backend do macOS lê arquivos via `NSPasteboard`; o do Linux lê
  `text/uri-list` com `wl-paste`/`xclip` quando disponível.
- [x] `ImageGrab.grabclipboard()` é envolvido por tratamento de
  `NotImplementedError`/`OSError`; a falta de ferramentas no Linux não derruba
  a thread.
- [x] `copiar_texto()` usa pywin32, `pbcopy` ou `wl-copy`/`xclip`/`xsel`,
  conforme o sistema. No Linux/X11, `xsel` cobre somente texto; imagens
  exigem `xclip` ou `wl-paste`.
- [x] O polling do clipboard só acontece enquanto uma captura está armada.
- [x] Os atalhos e ferramentas de captura são específicos por sistema:
  Windows (`Print Screen`, `Win+Shift+S`, `Ctrl+Win+S`), macOS
  (`Ctrl+Cmd+Shift+4`, `Ctrl+Cmd+S`) e Linux (`Print Screen`, `Ctrl+Alt+S`).
- [x] O macOS copia a seleção para o clipboard com `screencapture -i -c`.

# Atalhos, instância e painel

- [x] `atalhos.py` usa `pynput`, com normalização de teclas e falha amigável;
  Wayland abre o painel como alternativa.
- [x] O macOS usa `Cmd+Shift+P` para o painel e não depende de Print Screen.
- [x] `instancia.py` usa mutex no Windows, `flock` no POSIX e avisos nativos.
- [x] O painel detecta a área útil no Windows, macOS e X11; em Wayland usa a
  tela inteira como fallback.
- [x] O painel usa fontes por sistema e a tabela de atalhos da plataforma.
- [x] Reabertura do painel pela segunda execução: se o app já está aberto,
  executá-lo de novo grava um pedido na pasta do usuário e a instância ativa
  mostra o painel, inclusive no macOS (`LSUIElement`) e no Wayland.
- [ ] Ícone de bandeja/menu bar: decisão adiada. A reabertura pela segunda
  execução cobre o caso de reabrir o painel; um ícone nativo continua fora
  desta entrega.
- [x] `app.py` redireciona `print`/`stderr` para log no executável e trata a
  ausência de Tkinter.

# Tesseract e caminhos

- [x] `caminhos.pasta_tesseract_embutido()` procura `tesseract.exe` ou
  `tesseract`, configura `TESSDATA_PREFIX` e as bibliotecas POSIX.
- [x] `ocr._localizar_tesseract()` cobre PATH, Program Files, Homebrew e
  `/usr/bin`.
- [x] O Tesseract é empacotado com DLLs no Windows, dylibs no macOS e
  bibliotecas compartilhadas no Linux; os scripts estão em `empacotamento/`.
- [x] `build_macos.sh` resolve dependências `@rpath`/`@loader_path` do
  Homebrew e reescreve para `@loader_path`, já que as dylibs ficam lado a lado.
- [x] `platformdirs` fornece as pastas nativas de dados/log em cada sistema.
- [x] No código-fonte, `PASTA_RESULTADOS` fica na raiz do projeto,
  independentemente do diretório de lançamento.

# Empacotamento

- [x] `empacotamento/ocr_capturas.spec` é cross-platform, com hidden imports
  de `pynput`, ícone por sistema, `BUNDLE` no macOS e `version_info` no
  Windows.
- [x] `build.ps1` continua sendo o build Windows; `build_macos.sh` e
  `build_linux.sh` cobrem macOS e Linux.
- [x] O instalador Inno Setup continua sendo o pacote Windows; macOS usa
  `.dmg` e Linux usa AppImage.
- [x] `.github/workflows/release.yml` usa runners Windows, macOS Intel/Apple
  Silicon e Ubuntu, com testes, downloads de idiomas e publicação de assets.
- [x] `gerar_icone.py` gera `.ico`, `.icns` e `.png` com fontes por sistema.
- [x] PyInstaller roda nativamente em cada runner; não há compilação cruzada.
- [x] `ocr_capturas.spec` empacota o Tesseract como `Tree` fora do `Analysis`,
  preservando DLLs/dylibs e evitando conflito com o `libffi` do Python.

# Android (adiado)

- [ ] O modelo atual não se traduz para Android: não há Print Screen,
  Win+Shift+S, atalhos globais, polling de clipboard em segundo plano nem
  clipboard de imagem. O caminho correto seria MediaProjection com
  consentimento e serviço em primeiro plano, compartilhamento de imagem via
  intent, ou outro gatilho nativo.
- [ ] Desde o Android 10, a leitura do clipboard em segundo plano é restrita ao
  app em foco/IME padrão; não é possível manter o laço de 80 ms atual.
- [ ] `tkinter` não faz parte do python-for-android e não é uma opção para APK.
  O painel teria que ser reimplementado em Android nativo ou Kivy.
- [ ] `pywin32`, `keyboard` e `ctypes.WinDLL` não existem no Android.
  `pytesseract` depende de um executável externo; no Android o comum é ML Kit
  ou uma biblioteca nativa como `tesseract4android`.
- [ ] Armazenamento, ciclo de vida, permissões de notificação, restrições de
  execução em segundo plano e execução de binários em dados do app são
  diferentes e não estão previstos no código.
- [ ] No Termux dá para rodar Python e talvez Tesseract, mas isso não equivale
  ao app: não há clipboard de imagem, atalhos globais nem painel Tk.
  "Executável" no Android significa APK/AAB, não um binário PyInstaller.

# Documentação e validação

- [x] `README.md`, `AGENTS.md`, `GUIA_PYTHON.md`, `TAREFA_SALVAR_TEXTO.md`,
  `empacotamento/LEIA-ME.txt`, docstrings e workflow foram atualizados para
  Windows, macOS e Linux.
- [x] Há testes automatizados em `testes/`; `python -m pytest -q` passa (26
  testes no Windows em 20/12/2026).
- [x] Validação Linux via WSL Ubuntu: `compileall` e os 24 testes então
  existentes passaram em 18/11/2026. O `tkinter` e os atalhos nativos não foram
  exercitados; isso não substitui a validação nativa/CI.
- [ ] Validação nativa de macOS e Linux (runtime, `.dmg` e AppImage) ainda
  precisa ser feita no CI ou nesses sistemas; o Windows não consegue validar
  os outros pacotes.
- [x] O build local de validação (1.0.99) gerou executável, ZIP portátil e
  instalador Windows. O Tesseract embutido passou em `--list-langs` e no OCR
  direto; o executável importou `_ctypes` e iniciou com o motor `por+eng`; o
  ZIP contém o `LEIA-ME.txt`. A instalação silenciosa, a abertura do app, a
  reabertura do painel pela segunda execução e a desinstalação foram testadas.
