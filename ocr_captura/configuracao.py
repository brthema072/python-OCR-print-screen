"""Configurações do aplicativo.

Este é o arquivo que você deve editar para ajustar o comportamento do OCR.
Em Python, nomes em MAIÚSCULAS são uma convenção para constantes: valores que
não devem ser alterados enquanto o programa está rodando.
"""

# Idiomas do Tesseract, no formato que ele aceita. "por+eng" usa português e
# inglês juntos. No código-fonte, os arquivos .traineddata precisam estar
# instalados (veja `tesseract --list-langs`). No build, o script copia estes
# idiomas para o pacote.
IDIOMAS_TESSERACT = "por+eng"

# Caminho do executável do Tesseract. Deixe vazio para o app procurar no PATH
# e nas pastas padrão de cada sistema (Program Files no Windows, Homebrew no
# macOS e /usr/bin no Linux). No executável, a cópia embutida tem prioridade.
CAMINHO_TESSERACT = ""

# Tempo máximo, em segundos, para o usuário concluir o recorte.
ESPERA_CAPTURA_SEGUNDOS = 30.0

# Intervalo entre as verificações da área de transferência.
# 0.08 s = 80 ms. Valores menores que isso gastam CPU sem melhorar a resposta.
INTERVALO_VERIFICACAO_SEGUNDOS = 0.08

# O OCR começa ligado. O painel lateral (Alt+P no Windows/Linux, Cmd+Shift+P
# no macOS) pode alternar em tempo de execução; a escolha fica salva entre
# execuções.
OCR_ATIVO = True

# Se True, copia o texto reconhecido para a área de transferência.
# Atenção: isso substitui a imagem capturada. O painel lateral também pode
# alterar esta opção em tempo de execução.
COPIAR_RESULTADO = True

# Os motores de OCR acertam mais em imagens maiores. Capturas cujo maior lado
# seja menor que LADO_ALVO_OCR são ampliadas, respeitando ESCALA_MAXIMA.
LADO_ALVO_OCR = 2500
ESCALA_MAXIMA = 2.0

# Só vale a pena ampliar se o ganho for de pelo menos 20%.
FATOR_MINIMO_DE_AMPLIACAO = 1.2

# Extração de texto claro sobreposto (títulos de vídeo, legendas, etc.).
# O app procura pixels claros e com baixa saturação (branco/cinza), separa
# as linhas e tenta o Tesseract em cada uma. A faixa de cobertura evita
# aplicar a extração em capturas comuns (fundo branco ou escuro).
TEXTO_CLARO_SATURACAO_MAXIMA = 0.14  # 0 = cinza; 1 = cor saturada
TEXTO_CLARO_BRILHO_MINIMO = 0.50     # 0 = preto; 1 = branco
TEXTO_CLARO_COBERTURA_MINIMA = 0.02  # 2% dos pixels da imagem
TEXTO_CLARO_COBERTURA_MAXIMA = 0.40  # 40% dos pixels da imagem

# A área de transferência pode ficar bloqueada por alguns milissegundos
# enquanto outro programa escreve nela. As operações tentam de novo
# TENTATIVAS_CLIPBOARD vezes, esperando INTERVALO_TENTATIVA_SEGUNDOS.
TENTATIVAS_CLIPBOARD = 5
INTERVALO_TENTATIVA_SEGUNDOS = 0.1

# Tempo máximo para um comando externo de clipboard (pbcopy, xclip, wl-copy)
# terminar. Evita que uma ferramenta travada bloqueie o monitor para sempre.
TEMPO_MAXIMO_COMANDO_CLIPBOARD_SEGUNDOS = 2.0

# Se True, salva o texto reconhecido em um arquivo .txt. O painel lateral
# também pode alterar esta opção em tempo de execução.
SALVAR_RESULTADO = True

# Pasta onde os arquivos serão salvos. No código-fonte, fica na raiz do
# projeto (ao lado de app.py), independentemente do diretório de onde o
# comando foi executado. No executável, fica na pasta de dados do usuário:
# %APPDATA%\OCR Capturas no Windows, ~/Library/Application Support no macOS e
# ~/.local/share no Linux. A pasta é criada automaticamente.
PASTA_RESULTADOS = "resultados_historico"

# Nome do aplicativo usado para montar as pastas nativas de dados e log. No
# Windows, as preferências ficam em %APPDATA%\OCR Capturas; no macOS e no
# Linux, o platformdirs escolhe o diretório apropriado.
PASTA_PREFERENCIAS = "OCR Capturas"
ARQUIVO_PREFERENCIAS = "preferencias.json"
