"""Lógica do OCR de capturas de tela.

O ponto de entrada continua sendo o `app.py`, na raiz do projeto. Este pacote
guarda as partes internas, separadas por responsabilidade:

- configuracao.py: valores que você pode ajustar;
- caminhos.py: recursos do executável e pastas de dados do usuário;
- imagens.py: conversão, ampliação e extração de texto claro sobreposto;
- area_transferencia.py: leitura/escrita da área de transferência;
- ocr.py: reconhecimento de texto com o Tesseract;
- atalhos.py: atalhos globais de teclado;
- captura_tela.py: abertura da ferramenta nativa de recorte em cada sistema;
- preferencias.py: opções alteráveis no painel, salvas em JSON;
- painel.py: painel lateral que edita as preferências;
- captura.py: laço principal que liga todas as peças;
- instancia.py: impede duas cópias e reabre o painel da instância ativa.
"""
