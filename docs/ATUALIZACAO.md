# Atualização e releases

## Usuários

A instalação recomendada é um clone Git. `sysrgb atualizar` ou `bash update.sh`:

1. Exige execução sem sudo e o aplicativo fechado.
2. Confere o remote oficial e a branch `main`.
3. Recusa alterações rastreadas locais e divergências que exijam merge.
4. Faz somente fast-forward com `git pull --ff-only`.
5. Atualiza o ambiente virtual e reinstala o atalho.

Cenas e logs estão fora do versionamento. O atualizador não usa `reset --hard`, não apaga perfis e não altera drivers/udev. Se houver conflito, faça backup e escolha conscientemente commit/stash; não use comandos destrutivos para contornar o aviso.

Arquivos ZIP de release não têm `.git`: para receber atualizações pelo comando, faça um clone em uma nova pasta e instale por ele. Preserve suas cenas fora do clone. Para voltar a uma versão, pare o aplicativo, faça backup das cenas e use um clone separado na tag desejada; a detecção de hardware precisa ser revalidada.

A opção `--verificar-atualizacoes` consulta `releases/latest` e compara versões estáveis X.Y.Z. Não baixa código e não altera arquivos. Uma melhoria em `main` pode existir antes da próxima release, pois a consulta de versão e o atualizador têm propósitos diferentes.

## Mantenedores

- Envie PRs pequenos e espere os testes passarem antes de merge.
- Registre mudanças em CHANGELOG e atualize `version.py` ao preparar uma release.
- Use X.Y.Z; versões 0.x continuam indicando evolução e compatibilidade parcial.
- Depois do merge e CI aprovado, crie a tag com o mesmo valor de `version.py`:

  ```bash
  git tag vX.Y.Z
  git push origin main vX.Y.Z
  ```

O workflow de release testa novamente, executa o guard de privacidade, cria o ZIP a partir de `git archive` e gera SHA256SUMS. Depois publica os dois arquivos em GitHub Releases. Isso inclui somente arquivos versionados, não o estado local do mantenedor. Confira a lista do pacote antes de divulgar.

PRs de terceiros não são aplicados automaticamente nos computadores dos usuários. Contribuições precisam entrar na branch oficial e o usuário precisa executar a atualização. O instalador de cada máquina gera seu próprio atalho com o caminho correto.
