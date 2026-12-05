# SysRGB

**Iluminação RGB e ARGB no Linux, com controle por componente e uma interface simples.**

[![Testes](https://github.com/MoacirJr10/SysRGB/actions/workflows/tests.yml/badge.svg)](https://github.com/MoacirJr10/SysRGB/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/MoacirJr10/SysRGB)](https://github.com/MoacirJr10/SysRGB/releases)
[![Licença GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)

## Veja o SysRGB

### Tela inicial

A interface reúne seleção de componentes, prévia da iluminação, RGB/ARGB, efeitos, brilho, velocidade e cenas. A detecção começa quando você clica em **Detectar dispositivos**.

![Tela inicial do SysRGB 0.3.0, com a lista de componentes vazia antes da detecção](docs/images/tela-inicial.png)

### Dispositivos e zonas detectados

Exemplo de inventário com ventoinhas, memórias RAM, zonas da placa-mãe e periféricos. Os itens e as capacidades variam conforme o hardware e o suporte do OpenRGB. O estado **Sem LEDs** identifica uma zona cuja quantidade precisa ser configurada, caso esse seja o conector utilizado.

![Exemplo de dispositivos e zonas detectados no SysRGB, com suas capacidades e estados](docs/images/dispositivos-detectados.png)

### Escolha de cores

O seletor permite ajustar vermelho, verde e azul e conferir a cor escolhida. Depois, os ajustes podem ser guardados na cena ou aplicados aos componentes selecionados.

![Seletor de cores do SysRGB com controles RGB e uma amostra da cor lavanda](docs/images/seletor-de-cores.png)

As capturas mostram a interface real da versão 0.3.0. A lista de dispositivos é um exemplo de detecção; ela não comprova a resposta física de todos os LEDs. Para experimentar sem hardware, use `sysrgb --demo`.

## Por que criei

Criei o SysRGB porque queria controlar, no Linux, a iluminação das ventoinhas, das memórias RAM e do water cooler em um só lugar. Esses componentes podem depender de controladoras e protocolos diferentes, e eu precisava entender o que cada dispositivo realmente permitia fazer.

O projeto começou com o controle de um conjunto específico de hardware e evoluiu para descoberta de dispositivos e zonas via OpenRGB, suporte a RGB/ARGB, cenas por componente, prévia dos efeitos e diagnóstico. A ideia é tornar esse controle mais claro e permitir que outras pessoas contribuam com melhorias e compatibilidade, sem prometer que qualquer hardware funcionará automaticamente.

## O que oferece

- Descoberta de dispositivos, zonas, modos e quantidade de LEDs pelo OpenRGB.
- Cor fixa, efeitos e ajustes de brilho/velocidade conforme as capacidades do componente.
- RGB uniforme ou ARGB por LED, quando o controlador anuncia suporte.
- Seleção múltipla e cenas JSON com ajustes próprios por componente.
- Prévia animada e demonstração com componentes simulados.
- Configuração explícita de quantidade de LEDs nas zonas compatíveis.
- Filas separadas para OpenRGB e o backend experimental de ventoinhas.
- Tratamento de desconexão, reconstrução de sessões e exportação de diagnóstico com redução de identificadores.
- Atualização por `sysrgb atualizar`, testes automáticos e releases versionadas.

**Versão inicial pública: 0.3.0.** É um projeto em desenvolvimento, com compatibilidade parcial. O envio de um comando confirma a comunicação, não a cor física do LED. O aplicativo controla iluminação; RPM, bomba e refrigeração não fazem parte do escopo.

## Requisitos

- Linux com Python **3.10 ou superior**, Tkinter, `venv`, Git e `flock` (util-linux).
- Para hardware: **OpenRGB AppImage**, `openrgb-python` e permissões de acesso aos dispositivos.
- Para a demonstração: Python e Tkinter; ela não detecta nem aciona hardware.
- GitHub/internet somente para instalar dependências, atualizar e consultar releases manualmente.

No Ubuntu/Debian:

```bash
sudo apt install git python3-venv python3-tk
```

O backend usa `fcntl`, dispositivos Linux e AppImage; Windows e macOS não são suportados nesta versão. Outros ambientes Linux podem exigir adaptação de pacotes/permissões.

## Instalar

```bash
git clone https://github.com/MoacirJr10/SysRGB.git "$HOME/.local/share/sysrgb"
cd "$HOME/.local/share/sysrgb"
bash install.sh
```

O instalador cria um ambiente virtual dentro da pasta do projeto e um atalho **SysRGB** no menu. Não executa controle RGB, não usa sudo e não instala drivers do sistema. Se `~/.local/bin` não estiver no PATH, use `~/.local/bin/sysrgb` ou `bash start.sh` dentro do projeto.

### Primeiro, conheça a demonstração

```bash
sysrgb --demo
```

Ela apresenta sete componentes fictícios. Selecione itens com Ctrl + clique, escolha cor/efeito e experimente **Aplicar seleção**. O arquivo [examples/cena-demo.json](examples/cena-demo.json) é uma cena fictícia para a demonstração.

Sem instalar dependências OpenRGB, também é possível executar `python3 app.py --demo` se Tkinter estiver disponível.

### Preparar o hardware

1. Obtenha o AppImage pelo [site oficial do OpenRGB](https://openrgb.org/), confira a origem e torne o arquivo executável.
2. O caminho padrão esperado é `~/Aplicativos/OpenRGB/OpenRGB.AppImage`. Para outro local:

   ```bash
   sysrgb --openrgb /caminho/para/OpenRGB.AppImage
   ```

3. Configure as [regras udev oficiais](https://openrgb.org/udev.html). O SysRGB não instala regras amplas nem altera SMBus/BIOS automaticamente. Não execute a interface como root.
4. Feche instâncias anteriores do OpenRGB/SysRGB que usem os mesmos dispositivos. O SysRGB inicia uma sessão própria do SDK em **127.0.0.1:6742**, encerrada ao fechar a aplicação.
5. Clique **Detectar dispositivos**, confira o diagnóstico e comece por um componente, efeito **Estático** e brilho moderado. Confira o resultado físico antes de testar efeitos nas demais zonas.

A demonstração funciona sem o AppImage. O OpenRGB não está incluído neste repositório nem nos arquivos de release.

## Usar

- **Guardar ajustes na seleção:** guarda o rascunho de configuração de cada componente.
- **Aplicar seleção:** guarda e envia os ajustes visíveis aos itens selecionados.
- **Aplicar cena guardada:** usa os ajustes individuais que já foram guardados.
- **Salvar/Carregar cena:** exporta/importa cenas JSON; carregar não envia cores automaticamente.
- **Parar efeito:** encerra a animação e mantém a última cor. Para apagar a iluminação, aplique o efeito **Desligado**.
- **Configurar LEDs:** somente para zonas que permitam redimensionamento, com quantidade física conhecida e confirmação do OpenRGB.

Se o water cooler estiver conectado à placa-mãe, ele precisa aparecer em uma zona correspondente ao conector ARGB. Uma zona com zero LEDs exige configuração explícita; não adivinhe a quantidade. Componentes ligados ao mesmo controlador podem compartilhar modo/cor. Veja [compatibilidade](docs/COMPATIBILIDADE.md).

## Atualizar

Feche o aplicativo, incluindo a demonstração, e execute:

```bash
sysrgb atualizar
```

Ou, dentro do clone:

```bash
bash update.sh
```

O atualizador verifica a origem, exige a branch `main` e recusa sobrescrever alterações rastreadas locais. Ele usa `git pull --ff-only` e reinstala as dependências e o atalho. Cenas, logs e configurações pessoais não fazem parte do Git. **Não há atualização silenciosa nem downloads automáticos ao abrir a interface.**

Para consultar manualmente a release mais recente:

```bash
sysrgb --verificar-atualizacoes
sysrgb --version
```

Melhorias de colaboradores chegam aos usuários depois de revisão e merge em `main`; releases marcam versões para consulta e download. Pacotes ZIP são úteis para testar o código, mas a atualização automática deste projeto exige instalação por Git. Veja [política de atualização e releases](docs/ATUALIZACAO.md).

## Privacidade e diagnóstico

A versão pública foi preparada com uma lista explícita de fontes. Não inclui cenas do computador de desenvolvimento, inventários brutos, logs, ambiente virtual, caminhos de usuário, credenciais ou histórico privado.

O programa guarda logs localmente em `${XDG_STATE_HOME:-~/.local/state}/sysrgb`. Eles podem conter nomes e localizações do hardware; não os publique sem revisão. A exportação de diagnóstico remove campos de localização, serial e identificadores diretos conhecidos e substitui IDs por rótulos locais. Texto livre ainda precisa ser conferido antes de compartilhar.

```bash
sysrgb --demo --inventario
sysrgb --inventario > diagnostico-para-revisar.json
```

A segunda opção detecta hardware. Não há envio automático de inventário nem telemetria adicionada pelo SysRGB. OpenRGB e bibliotecas externas têm suas próprias funcionalidades e políticas. A consulta de atualização faz uma requisição HTTPS ao GitHub quando você a solicita. [Detalhes de privacidade](docs/PRIVACIDADE.md).

## Contribuir

Correções, testes, documentação e relatos de compatibilidade são bem-vindos. Consulte [CONTRIBUTING.md](CONTRIBUTING.md), abra uma issue com o modelo e envie um pull request com mudanças pequenas e verificáveis.

```bash
python3 -m unittest discover -s tests -v
```

Os testes usam simulações e não comprovam comportamento físico de dispositivos. Relatos de compatibilidade devem distinguir descoberta, comando enviado e efeito observado. Não inclua serial, IP, token, e-mail privado ou logs brutos em issues/PRs.

## Licença e créditos

Código do SysRGB sob **GPL-3.0-only**, conforme [LICENSE](LICENSE). Usa o [OpenRGB-Python](https://github.com/jath03/openrgb-python), também GPL-3.0, e se comunica com uma instalação externa do OpenRGB. Não há afiliação com fabricantes. Marcas e nomes de produtos pertencem aos respectivos titulares. Veja [THIRD_PARTY.md](THIRD_PARTY.md) e [CHANGELOG.md](CHANGELOG.md).
