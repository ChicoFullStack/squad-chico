---
execution: inline
agent: publisher
inputFile: squads/esoteric-social-content/output/instagram-content.md
outputFile: squads/esoteric-social-content/output/publication-result.md
---

# Step 09: Publicar no Instagram

Contexto: O usuário já revisou e aprovou as imagens e a legenda final (textos) do carrossel gerados na pasta de output deste run do pipeline.

Sua tarefa:
1. Leia o arquivo `instagram-content.md` gerado na pasta de output. Extraia dele a legenda final (junte gancho, corpo e chamada para ação).
2. Verifique na subpasta `images` do output os arquivos de imagem em formato JPEG.
3. Utilize a sua skill `instagram-publisher` passando a legenda extraída e as imagens geradas, para realizar a publicação.
4. Após o script concluir, salve em `publication-result.md` o status, o ID e o URL da postagem. Em caso de falha, registre o erro sem incluir tokens ou credenciais.
