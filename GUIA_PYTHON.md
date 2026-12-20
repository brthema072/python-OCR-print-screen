# Guia rápido de Python para entender este projeto

Este guia não é um curso completo de Python. Ele explica os recursos da
linguagem que aparecem neste app e aponta onde cada um é usado. A ideia é que
você consiga abrir qualquer arquivo de `ocr_captura/` e entender o que está
acontecendo.

Se você já programa em outra linguagem, comece pela seção **O caminho de uma
captura** e depois leia os arquivos na ordem sugerida no final.

> **Se você tem só 10 minutos:** leia as seções 1, 3, 5 e 6. Elas explicam o
> fluxo, o ponto de entrada, classes/`self` e por que o estado saiu dos
> `global`. Depois abra `ocr_captura/captura.py` e tente acompanhar o método
> `executar()` linha por linha.

---

## 1. O caminho de uma captura

O fluxo principal tem estas peças:

```text
atalho de teclado
       |
       v
MonitorCapturas.armar()          verifica se o OCR está ligado
       |
       v
laço do monitor (a cada 80 ms)   só enquanto a captura está armada
       |
       v
AreaTransferencia.ler_imagem()   pega a imagem do clipboard
       |
       v
MotorOcr.reconhecer()            Tesseract
       |
       v
console/log + resultado          copia e/ou salva conforme as preferências

atalho do painel
       |
       v
PainelLateral.alternar()         coloca um pedido na fila
       |
       v
mainloop do Tkinter              edita GerenciadorPreferencias
```

O `app.py` só monta as peças:

```python
motor = MotorOcr()
area = AreaTransferencia()
preferencias = GerenciadorPreferencias()
painel = PainelLateral(preferencias)
monitor = MonitorCapturas(motor, area, preferencias, painel.alternar)

threading.Thread(target=monitor.executar, daemon=True).start()
painel.executar()  # roda o mainloop do Tkinter na thread principal
```

Cada classe tem uma responsabilidade. Isso é o que torna o código mais fácil
de ler: em vez de um arquivo com tudo, você pode entender uma peça por vez.

---

## 2. Módulos, pacotes e imports

Em Python, **todo arquivo `.py` é um módulo**. O arquivo
`ocr_captura/ocr.py`, por exemplo, é o módulo `ocr_captura.ocr`.

Uma pasta com um `__init__.py` é um **pacote**. É o caso de `ocr_captura/`.
O `__init__.py` pode estar vazio; neste projeto ele só tem uma docstring
explicando a estrutura.

Os imports funcionam assim:

```python
# Importa o módulo inteiro. Depois usamos Image.open, Image.new etc.
from PIL import Image

# Importa apenas uma classe/função do módulo.
from ocr_captura.ocr import MotorOcr

# Import relativo: o ponto significa "módulo irmão dentro do mesmo pacote".
from .configuracao import OCR_ATIVO
```

O import relativo (`from .configuracao import ...`) só funciona dentro de um
pacote. Ele deixa claro que `configuracao.py` é uma peça interna do projeto,
não uma biblioteca externa.

Quando você roda `python app.py`, o Python coloca a pasta do `app.py` no
`sys.path`. Por isso `from ocr_captura...` funciona: o pacote está ao lado do
`app.py`.

---

## 3. O ponto de entrada: `app.py`

No fim do arquivo existe esta construção:

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

- `__name__` é uma variável que o Python cria automaticamente em todo módulo.
- Quando o arquivo é executado diretamente (`python app.py`), `__name__` vale
  `"__main__"`.
- Quando o arquivo é importado por outro (`import app`), `__name__` vale
  `"app"`.

Ou seja: o bloco só executa quando o arquivo é o programa principal. Isso
permite importar funções do `app.py` em testes sem iniciar o app inteiro.

`main()` devolve um número inteiro: `0` para sucesso, `1` para erro. O
`raise SystemExit(...)` encerra o processo com esse código. É o equivalente
ao `exit code` de outras linguagens.

Antes de montar as peças, `main()` configura a saída para o log (quando o
executável não tem console) e adquire a instância única. A montagem em si fica
em `_executar()`; os detalhes do modo congelado estão na seção 16.

---

## 4. Funções e type hints

Uma função em Python usa `def`, dois-pontos e **indentação** (não chaves):

```python
def preparar_para_ocr(imagem: Image.Image) -> Image.Image:
    imagem = converter_para_rgb(imagem)
    ...
```

- `imagem: Image.Image` é um **type hint**: documenta que o parâmetro deve ser
  um objeto `Image` do Pillow.
- `-> Image.Image` documenta o tipo do retorno.
- Type hints **não são verificados em tempo de execução** por padrão. Eles
  servem para IDEs, leitura humana e ferramentas como `mypy` e Pyright.
- `Image.Image` é a classe `Image` dentro do módulo `Image` do Pillow. O
  primeiro `Image` é o módulo; o segundo, a classe.

Outros tipos que aparecem no projeto:

```python
# str = texto
def copiar_texto(self, texto: str) -> bool: ...

# "ou None" = o valor pode ser uma imagem ou None (ausência de valor).
def ler_imagem(self) -> Image.Image | None: ...

# Lista de strings, como os caminhos devolvidos pelo Explorer.
def _ler_primeira_imagem(caminhos: list[str]) -> Image.Image | None: ...

# Lista de tuplas com os limites de cada faixa de texto.
def _faixas_de_linhas(mascara: np.ndarray) -> list[tuple[int, int]]: ...

# Uma função que recebe str e não devolve nada (None).
def __init__(self, ao_armar: Callable[[str], None]) -> None: ...
```

O operador `|` em tipos é o **union type**. `Image.Image | None` significa
"uma imagem ou `None`". Ele exige Python 3.10+; é por isso que o README pede
essa versão.

`None` é o "nada" do Python. É parecido com `null`/`nil` de outras linguagens,
mas é um objeto único e não um valor especial da sintaxe.

---

## 5. Classes, `self` e `@staticmethod`

Uma classe agrupa estado (atributos) e comportamento (métodos):

```python
class MotorOcr:
    def __init__(self) -> None:
        self._tesseract, self._idiomas_tesseract = self._carregar_tesseract()
```

- `__init__` é o construtor. Ele roda quando você faz `MotorOcr()`.
- `self` é a instância atual, passada explicitamente. Em Python, você escreve
  `self` no parâmetro; em outras linguagens ele é implícito (`this`).
- `self._tesseract` é um atributo da instância.
- O `_` no começo do nome é uma **convenção de privacidade**: significa "não
  use isso fora da classe". O Python não impede o acesso; é um acordo entre
  programadores.

`@staticmethod` cria um método que não recebe `self` e não acessa estado da
instância:

```python
class MotorOcr:
    @staticmethod
    def _escolher_texto(padrao: str, alternativo: str) -> tuple[str, bool]:
        ...
```

Ele é chamado como `MotorOcr._escolher_texto(...)` ou
`self._escolher_texto(...)`. Usamos quando a função é relacionada à classe,
mas não precisa de uma instância para funcionar.

### `@dataclass`

Em `captura.py`:

```python
@dataclass(frozen=True)
class CapturaArmada:
    origem: str
    sequencia_base: int
    prazo: float
```

`@dataclass` é um **decorator**. Ele gera automaticamente `__init__`,
`__repr__` e `__eq__` a partir dos campos declarados. Sem ele, você teria que
escrever manualmente:

```python
def __init__(self, origem, sequencia_base, prazo):
    self.origem = origem
    self.sequencia_base = sequencia_base
    self.prazo = prazo
```

Com `frozen=True`, o objeto fica **imutável**: tentar fazer
`captura.prazo = 10` gera um erro. Isso é útil com threads: um objeto criado
nunca muda no meio da leitura por outra thread.

O mesmo padrão aparece em `preferencias.py`:

```python
@dataclass(frozen=True)
class Preferencias:
    ocr_ativo: bool
    copiar_texto: bool
    salvar_resultado: bool
```

Quando o painel altera uma opção, `dataclasses.replace` cria outro objeto com
o campo trocado. O monitor que estiver lendo a fotografia antiga termina com
um estado consistente.

### `is` versus `==`

Em `MonitorCapturas._concluir`:

```python
if self._captura is captura:
    self._captura = None
```

- `==` compara **valores** (e o `@dataclass` gera um `__eq__` que compara os
  campos).
- `is` compara **identidade**: "é exatamente o mesmo objeto na memória?".

Aqui queremos desarmar somente a captura que acabamos de processar. Se outra
captura foi armada nesse meio-tempo, ela é outro objeto e deve continuar
armada. Por isso usamos `is`.

---

## 6. Por que o estado saiu dos `global`

A versão anterior usava variáveis de módulo:

```python
_tesseract: ModuleType | None = None
_armado_ate = 0.0
_sequencia_base = 0
```

e cada função precisava declarar:

```python
global _tesseract, _armado_ate
```

Em Python, atribuir a uma variável de módulo dentro de uma função exige
`global`. Ler não exige. Isso é uma fonte comum de bugs: é fácil esquecer o
`global` e criar uma variável local sem perceber.

No refactor:

- o motor de OCR virou o atributo `self._tesseract` de `MotorOcr`;
- o estado da captura virou `self._captura` de `MonitorCapturas`;
- o lock virou `self._lock` de `MonitorCapturas`;
- as opções alteráveis pelo painel viraram `GerenciadorPreferencias`.

Vantagens:

1. Fica claro quem pode alterar cada estado.
2. A classe pode ser instanciada em um teste sem contaminar o resto do app.
3. Não há `global` espalhado.
4. O estado compartilhado e o lock ficam juntos, no mesmo lugar.

Constantes como `ESPERA_CAPTURA_SEGUNDOS` continuam no módulo de configuração.
Isso é normal: constantes não mudam durante a execução. Já `OCR_ATIVO`,
`COPIAR_RESULTADO` e `SALVAR_RESULTADO` são apenas os **valores padrão**;
depois que o painel altera uma opção, o estado vive em
`GerenciadorPreferencias` e é salvo em JSON.

---

## 7. Exceptions: `try`, `except`, `finally` e `raise`

Python usa exceções para erros. O padrão é:

```python
try:
    texto = self._motor.reconhecer(imagem)
except Exception as erro:
    print(f"[OCR] Erro ao reconhecer a imagem: {type(erro).__name__}: {erro}")
    return
```

- `try` contém o código que pode falhar.
- `except Tipo as nome` captura um tipo de erro e dá um nome a ele.
- `return` dentro do `except` encerra o método sem relançar o erro.

Em `ocr.py` criamos uma exceção específica:

```python
class OcrIndisponivelError(RuntimeError):
    """Lançado quando o Tesseract não está disponível."""
```

Ela herda de `RuntimeError`. O `app.py` captura **somente** esse tipo:

```python
try:
    motor = MotorOcr()
except OcrIndisponivelError as erro:
    print(f"[OCR] {erro}", file=sys.stderr)
    return 1
```

Isso é intencional. Erros esperados têm uma mensagem amigável; bugs
inesperados continuam mostrando o traceback, o que ajuda a diagnosticar.

O `finally` aparece no backend Windows de `area_transferencia.py`:

```python
self._clipboard.OpenClipboard()
try:
    self._clipboard.EmptyClipboard()
    self._clipboard.SetClipboardText(
        texto,
        self._constantes.CF_UNICODETEXT,
    )
finally:
    self._clipboard.CloseClipboard()
```

O `finally` executa mesmo se o código do `try` falhar. Assim o clipboard nunca
fica travado. Se `OpenClipboard()` falhar, o `try` nem começa, então não há o
que fechar.

### Capturas amplas de `Exception`

Em `AreaTransferencia.copiar_texto`, capturamos `Exception` de propósito:

```python
except Exception:
    ...
```

Os backends externos (`pywin32`, `pbcopy`, `xclip`, `wl-copy`) podem lançar
tipos diferentes conforme o motivo da falha. Como a estratégia é "tentar de
novo algumas vezes", não importa o tipo exato. Em geral, capturar `Exception`
é um cheiro de código ruim; aqui há um comentário explicando a decisão.

---

## 8. `with` e context managers

O `with` garante que um recurso seja liberado no final, mesmo se ocorrer erro:

```python
with self._lock:
    self._captura = CapturaArmada(...)
```

Por baixo dos panos, o objeto do `with` implementa `__enter__` e `__exit__`.
No caso do `Lock`, `__enter__` adquire o lock e `__exit__` libera. É o mesmo
papel do `try/finally`, mas mais curto e impossível de esquecer.

Outro exemplo:

```python
with Image.open(caminho) as imagem:
    return converter_para_rgb(imagem)
```

Aqui o `with` fecha o arquivo de imagem quando o bloco termina. Repare que
`_ler_primeira_imagem` chama `converter_para_rgb(imagem).copy()` antes de
sair do `with`. Isso é necessário porque `Image.open` é **preguiçoso**: ele
pode ler os pixels do arquivo só quando alguém acessa a imagem. O `copy()`
carrega os dados em memória, então a imagem continua válida depois que o
arquivo é fechado.

---

## 9. Threads, callbacks e locks

Este app tem mais de uma thread:

- a thread principal executa o `mainloop` do Tkinter, que mantém o painel
  lateral;
- uma thread `daemon` executa `MonitorCapturas.executar()` e o laço `while`;
- a biblioteca `pynput` executa os callbacks dos atalhos em uma thread
  interna dela;
- o atalho de recorte pelo app cria uma thread extra para esperar o usuário
  soltar as teclas antes de abrir a ferramenta nativa;
- uma thread `daemon` observa o arquivo de pedido de reabertura do painel
  quando o app é executado novamente.

### Callback

Um **callback** é uma função passada para outra pessoa chamar depois. Em
`captura.py`:

```python
fabrica = criar_atalhos or Atalhos
self._atalhos = fabrica(self.armar, ao_abrir_painel)
```

Estamos passando os métodos `armar` e `alternar` como valores. `Atalhos`
guarda essas funções e as chama quando um atalho é pressionado:

```python
from pynput import keyboard

atalho = keyboard.HotKey(
    [keyboard.Key.print_screen],
    lambda: self._ao_armar("Print Screen"),
)
```

`self.armar` é um **bound method**: já sabe qual é o `self`, então não precisa
receber o monitor como argumento.

`lambda` cria uma função anônima de uma linha. Aqui ela é necessária porque
o `HotKey` chama o callback sem argumentos, mas queremos passar a origem
`"Print Screen"`.

### Thread daemon

```python
threading.Thread(
    target=self._abrir_ferramenta_recorte,
    daemon=True,
).start()
```

- `target` é a função que a thread vai executar.
- `.start()` inicia a thread.
- `daemon=True` significa que essa thread não impede o programa de encerrar.
  Se o usuário fechar o app, ela morre junto.

A espera acontece em outra thread porque o callback do teclado deve terminar
rápido. Se ele dormisse 3 segundos, poderia atrasar o tratamento de outros
atalhos.

O monitor de capturas também roda em uma thread `daemon`, criada no `app.py`:

```python
threading.Thread(
    target=monitor.executar,
    daemon=True,
    name="monitor-capturas",
).start()
```

Assim o `mainloop` do Tkinter fica livre para desenhar o painel e responder
aos cliques.

### Lock

`threading.Lock` é um cadeado: só uma thread entra no bloco por vez.

```python
with self._lock:
    captura = self._captura
    if captura is None or time.monotonic() < captura.prazo:
        return
    self._captura = None
```

Sem o lock, duas threads poderiam ler e alterar `_captura` ao mesmo tempo. Um
exemplo de problema: o laço do monitor decide cancelar uma captura antiga
enquanto um atalho acabou de armar uma nova; sem proteção, o cancelamento
poderia apagar a captura nova.

O CPython tem o **GIL** (Global Interpreter Lock), que faz apenas uma thread
executar bytecode por vez. Isso não dispensa o lock: o GIL não torna um
conjunto de operações atômicas, e a lógica de "ler, verificar e limpar" precisa
ser protegida como uma unidade.

### Tkinter, fila e thread principal

O Tkinter não é seguro para acesso concorrente. A regra do projeto é: **todos
os widgets são criados e alterados na thread principal**. O callback do
atalho do painel roda na thread do `pynput`, então ele não pode chamar
`root.deiconify()` diretamente. Em `painel.py`, ele só coloca um pedido na
fila:

```python
def alternar(self) -> None:
    self._fila.put("alternar")
```

O laço do Tk consome a fila de tempos em tempos:

```python
def _processar_fila(self) -> None:
    ...
    evento = self._fila.get_nowait()
    if evento == "alternar":
        self._alternar_janela()
    ...
    self._root.after(INTERVALO_FILA_MS, self._processar_fila)
```

- `queue.Queue` é thread-safe: várias threads podem colocar e tirar itens
  sem um lock manual.
- `root.after(ms, funcao)` agenda uma função para rodar no futuro, na thread
  do `mainloop`.
- `root.mainloop()` mantém a janela viva e processa os eventos. O `app.py`
  chama `painel.executar()` na thread principal.
- O monitor de capturas fica em uma thread `daemon` para não bloquear o
  `mainloop`.

O interruptor do painel é um `tk.Canvas` pequeno. Em vez de usar o
`Checkbutton` nativo, desenhamos o trilho e o botão com `create_oval` e
`create_rectangle`; isso mantém as cores do tema iguais no Windows. O evento
de clique só troca o valor e chama o callback que atualiza
`GerenciadorPreferencias`.

### Segunda instância e arquivo de pedido

Se o app já está aberto, executá-lo de novo não deve criar outra cópia. A
segunda execução precisa avisar a primeira sem tocar no Tkinter dela. Em
`instancia.py`, a segunda cópia grava um arquivo pequeno na pasta de dados do
usuário e encerra:

```python
temporario.write_text("abrir_painel", encoding="utf-8")
os.replace(temporario, self._caminho)
```

`os.replace` renomeia o arquivo de uma vez. Assim, a primeira instância nunca
enxerga um arquivo pela metade: ou o pedido ainda não existe, ou já está
completo. A primeira instância mantém uma thread `daemon` que espera pelo
intervalo e verifica o arquivo:

```python
while not self._parar.wait(self._intervalo):
    if self._consumir():
        ao_receber()
```

Quando o arquivo aparece, a thread o remove e chama o callback recebido. No
`app.py`, esse callback é `painel.abrir`, que só coloca um pedido na fila do
Tkinter. A thread da instância nunca mexe em widgets diretamente.

O `_parar` é um `threading.Event`: `wait(intervalo)` dorme pelo intervalo e
devolve `True` assim que `parar()` chama `set()`. Isso encerra a thread logo
no fechamento do app, sem esperar o próximo ciclo.

---

## 10. Listas, dicionários, comprehensions e generators

### List comprehension

Em `_carregar_tesseract`:

```python
desejados = [tag for tag in IDIOMAS_TESSERACT.split("+") if tag]
disponiveis = [tag for tag in desejados if tag in instalados]
```

Uma list comprehension percorre uma coleção e aplica um filtro, criando uma
lista nova. É equivalente a:

```python
desejados = []
for tag in IDIOMAS_TESSERACT.split("+"):
    if tag:
        desejados.append(tag)
```

### Generator expression

Em `_carregar_tesseract`:

```python
faltando = ", ".join(tag for tag in desejados if tag not in instalados)
```

A expressão dentro do `join` é um **generator**: ela produz um item por vez,
sem criar uma lista intermediária. `join` é um método de string: ele usa o
separador (`", "`) para juntar todos os itens.

### `range`

```python
for tentativa in range(1, TENTATIVAS_CLIPBOARD + 1):
```

`range(1, 6)` gera `1, 2, 3, 4, 5`. O limite superior é **exclusivo**; por isso
o `+ 1` quando queremos incluir a última tentativa.

### Truthiness

Python considera alguns valores "falsos" em um `if`: `False`, `None`, `0`,
`""`, listas vazias e dicionários vazios. Por isso o código pode escrever:

```python
if not texto:
    print("[OCR] O Tesseract não encontrou texto.")
```

em vez de `if texto == ""`. Também usamos:

```python
instalados = ", ".join(...) or "nenhum"
```

Se o `join` devolver string vazia, o `or` usa `"nenhum"`.

### `isinstance`

```python
if isinstance(dados, Image.Image):
    ...
if isinstance(dados, list):
    ...
```

`isinstance` verifica o tipo em tempo de execução. É útil porque
`ImageGrab.grabclipboard()` pode devolver uma imagem, uma lista de caminhos ou
`None`.

---

## 11. Imagens com Pillow

O Pillow (`PIL`) é a biblioteca de imagens. Os pontos principais:

```python
# Modo é o formato dos pixels: RGB, RGBA (com transparência), L (cinza) etc.
if imagem.mode == "RGB":
    return imagem

# Converte para RGBA para ter um canal alfa separado.
rgba = imagem.convert("RGBA")

# Cria uma imagem branca do mesmo tamanho.
fundo = Image.new("RGB", rgba.size, (255, 255, 255))

# Cola a imagem usando o canal alfa como máscara.
fundo.paste(rgba, mask=rgba.getchannel("A"))
```

Depois, `preparar_para_ocr` amplia a imagem:

```python
fator = min(ESCALA_MAXIMA, LADO_ALVO_OCR / maior_lado)
...
return imagem.resize(novo_tamanho, Image.Resampling.LANCZOS)
```

- `min` devolve o menor valor; isso impede passar de `ESCALA_MAXIMA`.
- `round` arredonda para o inteiro mais próximo.
- `Image.Resampling.LANCZOS` é o algoritmo de reamostragem. Ele costuma dar
  bordas mais nítidas para texto do que o padrão.

Os motores de OCR trabalham melhor com uma imagem RGB sem transparência, então
`converter_para_rgb` "achata" a imagem sobre branco antes de qualquer coisa.

### Texto claro sobreposto

Títulos de vídeo e legendas costumam ser brancos ou cinzas sobre um fundo
colorido. Para esses casos, `extrair_regioes_texto_claro` calcula duas
grandezas por pixel:

```python
maior = rgb.max(axis=2)
menor = rgb.min(axis=2)
saturacao = (maior - menor) / maior
```

- `maior` é o brilho (o canal mais forte). Branco tem brilho alto.
- `saturacao` perto de 0 indica cinza/branco; perto de 1 indica cor forte.
- A máscara mantém pixels com brilho alto e saturação baixa.

Depois, o código soma a máscara nas linhas e colunas para achar faixas de
texto, recorta cada linha, amplia 4x e inverte as cores (texto preto em fundo
branco), que é o formato preferido do Tesseract. A faixa
`TEXTO_CLARO_COBERTURA_*` evita aplicar isso em capturas comuns, como uma tela
inteira branca.

---

## 12. As bibliotecas usadas pelo app

As bibliotecas externas precisam estar instaladas no ambiente virtual. As da
biblioteca padrão já vêm com o Python:

- **`tkinter`**: interface gráfica do painel lateral. É da biblioteca padrão;
  no Linux pode exigir `python3-tk` e no macOS com Homebrew pode exigir
  `python-tk`. O `mainloop` roda na thread principal.
- **`json`**: lê e grava o arquivo de preferências na pasta de dados do
  usuário (veja a seção 16.3).
- **`ctypes`**: chama APIs nativas do Windows, como `CreateMutexW` (instância
  única) e `MessageBoxW` (aviso quando o pedido de reabertura não pôde ser
  gravado).
- **`fcntl`**: trava de arquivo usada no macOS e no Linux para a instância
  única. Não existe no Windows, por isso o import é feito só dentro da classe
  POSIX.
- **`win32clipboard` / `win32con`** (pacote `pywin32`): backend de clipboard
  do Windows. `GetClipboardSequenceNumber()` devolve um número que muda a cada
  alteração.
- **`AppKit`** (PyObjC): backend do macOS; `NSPasteboard.changeCount()` tem o
  mesmo papel do contador do Windows.
- **`pynput`**: registra atalhos globais no Windows, macOS e Linux/X11. No
  macOS exige permissão de Acessibilidade/Monitoramento de Entrada; no
  Wayland pode não receber eventos, e o app abre o painel como alternativa.
- **`platformdirs`**: escolhe as pastas nativas de dados e log em cada
  sistema. Preserva `%APPDATA%\OCR Capturas` no Windows.
- **`pytesseract`**: ponte Python para o executável do Tesseract, o motor de
  OCR. Não inclui o executável nem os arquivos de idioma; no pacote, o
  Tesseract é copiado à parte para `_internal/tesseract`.
- **`numpy`**: arrays numéricos usados para calcular a máscara de texto claro
  (brilho e saturação) e localizar as linhas de texto.
- **`Pillow`**: manipulação de imagens e leitura do clipboard.

A maioria dessas bibliotecas usa extensões nativas (C/C++). Por isso a
instalação pode variar conforme o sistema e a versão do Python. O
`requirements.txt` usa marcadores de plataforma, por exemplo
`pywin32; sys_platform == "win32"` e
`pyobjc-framework-Cocoa; sys_platform == "darwin"`.

Ferramentas de build, que não entram no aplicativo:

- **PyInstaller**: transforma o pacote Python e suas dependências no
  executável e na pasta `_internal`.
- **Inno Setup** (Windows): embrulha a pasta gerada em um instalador `.exe`
  por usuário.
- **`hdiutil`** (macOS): cria o `.dmg`.
- **`appimagetool`** (Linux): cria o AppImage.
- **Pillow** (de novo): também gera os ícones `.ico`, `.icns` e `.png` em
  `empacotamento/gerar_icone.py`.

---

## 13. Ordem sugerida de leitura

1. **`ocr_captura/configuracao.py`** — só constantes e comentários.
2. **`ocr_captura/caminhos.py`** — `sys.frozen`, `_MEIPASS` e pastas do usuário.
3. **`ocr_captura/preferencias.py`** — dataclass imutável, lock e JSON.
4. **`ocr_captura/imagens.py`** — funções puras, fáceis de testar.
5. **`ocr_captura/area_transferencia.py`** — classes com métodos pequenos,
   retry e `try/finally`.
6. **`ocr_captura/ocr.py`** — o carregamento do Tesseract e a escolha do texto.
7. **`ocr_captura/atalhos.py`** — `pynput`, callbacks, normalização e threads.
8. **`ocr_captura/captura_tela.py`** — recorte nativo por sistema.
9. **`ocr_captura/painel.py`** — Tkinter, fila, Canvas e animação.
10. **`ocr_captura/captura.py`** — o laço principal, o lock e o estado.
11. **`ocr_captura/instancia.py`** — mutex/flock e pedido de reabertura do painel.
12. **`app.py`** — a montagem final, o log e o ciclo de vida das threads.

Ao ler, faça perguntas como:

- Qual é a entrada desta função?
- O que ela devolve?
- Ela altera algum estado compartilhado?
- O que acontece se der erro no meio?

---

## 14. Exercícios pequenos

### 1. Mudar uma configuração

Abra `ocr_captura/configuracao.py` e aumente `ESPERA_CAPTURA_SEGUNDOS` para
60. Rode o app e confirme que a mensagem de timeout demora mais.

### 2. Mostrar a origem no processamento

Hoje a mensagem é sempre `[OCR] Imagem recebida...`. Altere
`MonitorCapturas._processar` para receber também a captura e mostrar a origem:

```python
def _processar(self, captura: CapturaArmada, imagem: Image.Image) -> None:
    print(f"[{captura.origem}] Imagem recebida. Reconhecendo texto...")
```

Depois ajuste a chamada em `executar`. Isso exercita passagem de parâmetros e
uso de um `@dataclass`.

### 3. Salvar o texto em um arquivo

No final de `_processar`, antes de copiar, experimente:

```python
from pathlib import Path

Path("resultado.txt").write_text(texto, encoding="utf-8")
```

`Path` é a forma moderna de trabalhar com caminhos. `encoding="utf-8"` evita
problemas com acentos no Windows.

### 4. Testar a preparação de imagem

Instale o pytest no ambiente virtual:

```powershell
pip install pytest
```

Crie `testes/test_imagens.py`:

```python
from PIL import Image

from ocr_captura.imagens import preparar_para_ocr


def test_amplia_imagem_pequena():
    imagem = Image.new("RGB", (900, 240), "white")
    assert preparar_para_ocr(imagem).size == (1800, 480)


def test_converte_transparencia_para_rgb():
    imagem = Image.new("RGBA", (100, 100), (255, 255, 255, 0))
    assert preparar_para_ocr(imagem).mode == "RGB"
```

Rode com `pytest`. Repare que `preparar_para_ocr` não depende de Windows,
clipboard nem OCR: por isso é fácil de testar.

### 5. Trocar `print` por `logging`

Hoje o app usa `print`. Em projetos maiores, é comum usar `logging`:

```python
import logging

logging.basicConfig(level=logging.INFO, format="%(message)s")
logging.info("[OCR] Idioma: %s", idioma.display_name)
```

`logging` permite níveis (`DEBUG`, `INFO`, `WARNING`, `ERROR`), horários e
gravação em arquivo sem mudar a lógica.

### 6. Rodar ferramentas de estilo

```powershell
pip install ruff
ruff check .
ruff format .
```

`ruff` aponta imports não usados, variáveis sem uso e vários problemas de
estilo. `ruff format` formata o código automaticamente. É opcional, mas ajuda
a manter o projeto consistente.

### 7. Mudar o visual do painel

Em `ocr_captura/painel.py`, altere `LARGURA_PAINEL` ou as constantes `COR_*`.
Rode o app, pressione o atalho do painel (`Alt+P` no Windows/Linux ou
`Cmd+Shift+P` no macOS) e veja o resultado. O layout usa `pack`, então os
cartões se ajustam à largura automaticamente. Evite tocar em widgets fora da
thread principal.

---

## 15. Glossário rápido

| Termo | O que é neste projeto |
| --- | --- |
| **Módulo** | Um arquivo `.py`, como `ocr.py`. |
| **Pacote** | Uma pasta de módulos, como `ocr_captura/`. |
| **Função** | Bloco reutilizável; `def reconhecer(...)`. |
| **Método** | Função dentro de uma classe; recebe `self`. |
| **Classe** | Molde para criar objetos; `MotorOcr`. |
| **Instância** | Objeto criado a partir da classe; `motor = MotorOcr()`. |
| **Atributo** | Dado guardado no objeto; `self._tesseract`. |
| **Callback** | Função passada para ser chamada depois; `Atalhos(self.armar, ...)`. |
| **Thread** | Linha de execução independente dentro do processo. |
| **Thread daemon** | Thread que não impede o processo de encerrar. |
| **Lock** | Cadeado que impede duas threads de entrarem no mesmo bloco. |
| **Fila (`Queue`)** | Estrutura thread-safe para passar pedidos entre threads. |
| **Tkinter** | Biblioteca da interface; cria janelas e widgets. |
| **`mainloop`** | Laço do Tkinter que processa eventos na thread principal. |
| **Type hint** | Anotação de tipo; `imagem: Image.Image`. |
| **Dataclass** | Classe com `__init__`/`__repr__`/`__eq__` gerados. |
| **Context manager** | Objeto usado com `with`; libera recursos no final. |
| **Generator** | Sequência preguiçosa; produz um item por vez. |
| **GIL** | Lock global do CPython; não substitui um `Lock` de lógica. |
| **Mutex** | Objeto nomeado do Windows usado para garantir instância única. |
| **Modo congelado** | Código rodando dentro do executável (`sys.frozen`), sem o Python do sistema. |
| **`_MEIPASS`** | Pasta onde o PyInstaller coloca os recursos do executável. |
| **PyInstaller** | Ferramenta que cria o executável e a pasta `_internal`. |
| **Inno Setup** | Ferramenta que gera o instalador `.exe` do Windows. |
| **DMG** | Imagem de disco usada para distribuir o `.app` no macOS. |
| **AppImage** | Arquivo executável único usado para distribuir o app no Linux. |
| **Clipboard** | Área de transferência do sistema. |
| **OCR** | Reconhecimento óptico de caracteres. |

Se algum trecho ainda parecer mágico, uma boa técnica é isolar a função em um
arquivo de teste e imprimir os valores intermediários. Python favorece esse
tipo de experimentação: `print`, `type(valor)` e `help(função)` são ferramentas
de aprendizado.

---

## 16. Do código-fonte ao executável

Até aqui, o app sempre rodou com `python app.py`. Para entregar o programa a
outra pessoa, o projeto usa **PyInstaller** e scripts específicos de cada
sistema:

```text
Windows: dist/OCR-Capturas/OCR-Capturas.exe + _internal/
         dist/OCR-Capturas-<versão>-portable.zip
         dist/instalador/OCR-Capturas-<versão>-instalador.exe
macOS:   dist/OCR-Capturas.app
         dist/OCR-Capturas-<versão>.dmg
Linux:   dist/OCR-Capturas/
         dist/OCR-Capturas-<versão>-x86_64.AppImage
```

O PyInstaller não faz compilação cruzada: cada pacote precisa ser gerado no
próprio sistema. O workflow do GitHub Actions usa runners Windows, macOS Intel,
macOS Apple Silicon e Linux para cobrir isso.

### 16.1 `sys.frozen` e `sys._MEIPASS`

Dentro do executável, o Python define `sys.frozen = True` e aponta
`sys._MEIPASS` para a pasta de recursos (`_internal` no modo `--onedir`). O
código não pode assumir que `__file__` ou o diretório de trabalho apontam para
o projeto:

```python
def esta_empacotado() -> bool:
    return bool(getattr(sys, "frozen", False))


def pasta_recursos() -> Path:
    if esta_empacotado():
        base = getattr(sys, "_MEIPASS", None)
        if base is not None:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent
```

Essas funções ficam em `caminhos.py`. Os outros módulos pedem o caminho pronto
em vez de repetir `sys._MEIPASS`.

### 16.2 Tesseract embutido e `TESSDATA_PREFIX`

O pacote não instala o Tesseract no sistema. O build copia o binário e os
idiomas para `_internal/tesseract`:

- Windows: `tesseract.exe` e as DLLs;
- macOS: `tesseract` e as dylibs, com resolução de `@rpath` e
  `install_name_tool` ajustando os caminhos para `@loader_path`;
- Linux: `tesseract` e as bibliotecas compartilhadas, carregadas por
  `LD_LIBRARY_PATH`.

`pasta_tesseract_embutido()` configura:

```python
os.environ["TESSDATA_PREFIX"] = str(tessdata)
```

O `TESSDATA_PREFIX` deve apontar para a própria pasta `tessdata`. Se apontar
para a pasta pai, o comando `tesseract --list-langs` mostra nomes como
`tessdata/eng`, que não batem com o valor `eng` usado pelo `pytesseract`.

No macOS e no Linux, a função também prepara `DYLD_LIBRARY_PATH` ou
`LD_LIBRARY_PATH` para que o binário encontre as bibliotecas copiadas ao lado
dele. O Windows procura DLLs na pasta do executável automaticamente.

O `MotorOcr` dá prioridade ao Tesseract embutido; se ele não existir (por
exemplo, rodando pelo código-fonte), procura `CAMINHO_TESSERACT`, o `PATH` e os
caminhos comuns de Windows, Homebrew e `/usr/bin`.

### 16.3 Dados do usuário em cada sistema

A pasta de instalação pode ser somente leitura. Por isso, no pacote:

| Dado | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Preferências | `%APPDATA%\OCR Capturas` | `~/Library/Application Support/OCR Capturas` | `$XDG_DATA_HOME/OCR Capturas` |
| Histórico | `%APPDATA%\...\resultados_historico` | `~/Library/Application Support/...` | `$XDG_DATA_HOME/.../resultados_historico` |
| Log | `%LOCALAPPDATA%\OCR Capturas\ocr.log` | `~/Library/Logs/OCR Capturas/ocr.log` | `$XDG_STATE_HOME/OCR Capturas/log/ocr.log` |

O `platformdirs` centraliza essas escolhas. No código-fonte,
`pasta_resultados()` aponta para a raiz do projeto, independentemente do
diretório de onde `python app.py` foi chamado.

### 16.4 `print` sem console

O executável é gerado com `--windowed`: no Windows não há console e
`sys.stdout`/`sys.stderr` podem chegar como `None`. No macOS e no Linux eles
podem existir, mas apontar para um terminal invisível. Por isso `app.py`
chama `_configurar_saida()` antes de qualquer `print`:

- abre `ocr.log` no diretório nativo de log;
- substitui streams ausentes;
- no executável, usa `_SaidaDupla` para escrever no stream original **e** no
  log.

Se o log não puder ser criado, a saída é descartada em `os.devnull`; o app
continua funcionando.

### 16.5 `--painel`, instância única e notificações

O executável não mostra janela ao iniciar, porque precisa ficar em segundo
plano para ouvir os atalhos. `--painel` coloca um pedido na fila antes do
`mainloop` do Tkinter. O atalho do menu Iniciar usa isso; o início automático
usa o modo silencioso.

Duas cópias atrapalhariam os atalhos. `instancia.py` usa:

- Windows: mutex nomeado `OCR-Capturas-SingleInstance` via `ctypes`;
- macOS/Linux: arquivo de trava com `fcntl.flock`;
- outros sistemas: fallback sem bloqueio.

A segunda cópia grava um arquivo de pedido na pasta de dados do usuário. A
primeira instância observa esse arquivo em uma thread `daemon` e mostra o
painel por meio de `PainelLateral.abrir()`. Se a gravação falhar, a segunda
cópia avisa com `MessageBoxW` no Windows, `osascript` no macOS,
`notify-send`/`zenity` no Linux e, por fim, no console. O Inno Setup usa o
mesmo nome de mutex em `AppMutex`.

### 16.6 Como reproduzir os builds

Windows:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\empacotamento\build.ps1
```

macOS (requer Xcode Command Line Tools, Tesseract e `hdiutil`):

```bash
bash empacotamento/build_macos.sh 1.0.1
```

Linux (requer Tesseract, `ldd` e `appimagetool`):

```bash
bash empacotamento/build_linux.sh 1.0.1
```

O `build.ps1` valida o Tesseract, copia DLLs e idiomas, gera o ZIP e chama o
Inno Setup. O `build_macos.sh` copia dylibs e monta o `.dmg`. O
`build_linux.sh` copia bibliotecas, monta o `AppDir` e gera o AppImage.

O arquivo `empacotamento/version_info.txt` é um template com `__VERSAO__` e
`__VERSAO_TUPLA__`. O `build.ps1` substitui esses valores e gera
`build/version_info.txt`, usado pelo PyInstaller e pelo Inno Setup.

O guia completo, com os caminhos de saída e as opções, está no
[`README.md`](README.md), seção **Gerando os pacotes**.

### 16.7 Release automático no GitHub

O arquivo `.github/workflows/release.yml` é lido pelo GitHub Actions. O
gatilho é:

```yaml
on:
  push:
    branches: [main]
  workflow_dispatch:
```

`workflow_dispatch` permite rodar manualmente pela aba **Actions**. O
workflow declara `permissions: contents: write` para poder criar a release
com o token automático do GitHub.

A versão vem de `github.run_number`:

```yaml
env:
  VERSAO: 1.0.${{ github.run_number }}
```

A execução 42 gera `1.0.42` e a tag `v1.0.42`. Os jobs baixam os modelos de
`IDIOMAS_TESSERACT` (mais `osd`) de `tessdata_best`, instalam Tesseract e
`appimagetool`, rodam `compileall` e `pytest`, geram os artefatos de Windows,
macOS e Linux e publicam com a CLI `gh`:

```bash
gh release create "v$VERSAO" artefatos/* --target "$GITHUB_SHA" \
  --title "OCR de Capturas $VERSAO" --generate-notes
```

Se a release já existe, `gh release upload --clobber` substitui os assets.
Isso deixa a execução idempotente: reexecutar o workflow não cria outra
release para a mesma tag. O workflow inclui `SHA256SUMS.txt` e builds de
macOS Intel (`macos-15-intel`) e Apple Silicon (`macos-15`). Os scripts de
build validam o Tesseract embutido com `--list-langs` antes de gerar o ZIP, o
instalador, o `.dmg` ou o AppImage.

### 16.8 Android

O Android não é um alvo do PyInstaller e não está implementado nesta versão.
Não existe `Print Screen`, atalho global nem clipboard de imagem no fluxo
equivalente; o caminho correto seria `MediaProjection` com consentimento,
serviço em primeiro plano ou compartilhamento por intent. O painel Tkinter
também não faz parte do python-for-android. Veja `todo-list.md` para o
planejamento separado.
