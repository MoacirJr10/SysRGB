# Privacidade e dados locais

A publicação é feita a partir de uma lista explícita de fontes. O repositório e os pacotes de release não devem conter dados do computador do mantenedor: perfis reais, inventários, logs, ambiente virtual, credenciais e arquivos gerados ficam de fora.

O SysRGB não adiciona telemetria nem envia diagnósticos automaticamente. O SDK é local, em loopback. Consulta de release e instalação de dependências usam internet quando solicitadas; esses serviços recebem os dados normais de uma conexão HTTP, como IP de origem e versão informada no User-Agent.

Locais usados na máquina do usuário:

- `.venv/` dentro do clone: dependências.
- `~/.local/bin/sysrgb` e `~/.local/share/applications/sysrgb-control.desktop`: atalho gerado localmente.
- `${XDG_STATE_HOME:-~/.local/state}/sysrgb`: locks e logs locais, com rotação.
- Cenas: caminho escolhido na janela Salvar. Elas podem conter IDs persistentes de dispositivos e devem ser tratadas como dados locais.

O diagnóstico exportado substitui campos conhecidos de localização, serial, usuário, host e segredos por marcadores, troca IDs por rótulos sequenciais e reduz padrões de e-mail, IP e caminhos de home. Isso é uma redução de dados, não uma garantia de anonimização de qualquer texto livre. Revise nomes personalizados, avisos e mensagens antes de anexar arquivos.

O README, testes e exemplos públicos usam dados fictícios ou modelos/IDs públicos de produtos. A identidade pública da conta/repositório GitHub faz parte da hospedagem; nome civil, e-mail privado e dados do computador não são necessários para publicar o código.

O OpenRGB e suas dependências são projetos externos e não estão incluídos como binários. Consulte suas próprias documentações e políticas.

## Capturas de demonstração

As capturas em `docs/images/` são revisadas visualmente antes da publicação. Nomes técnicos de produtos podem aparecer como exemplo da interface; nomes de usuário, caminhos pessoais, IPs, seriais e credenciais devem ficar fora da imagem. O guard verifica estrutura e metadados PNG, mas não reconhece texto dentro dos pixels: essa revisão continua sendo humana.
