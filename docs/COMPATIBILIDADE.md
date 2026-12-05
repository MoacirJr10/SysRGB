# Compatibilidade

| Integração | Escopo atual | Limite |
|---|---|---|
| OpenRGB SDK | Descoberta dinâmica de dispositivos e zonas com Direct/Static/Solid/Fixed e controle de cor | Depende do suporte do OpenRGB, firmware, permissões e modo realmente implementado |
| RGB | Cor uniforme no alvo | Um controlador com cor global pode agrupar vários componentes |
| ARGB | Cor por LED nas zonas com Direct por LED | A interface não cria endereçamento que o hardware não oferece |
| Placa-mãe / water cooler ARGB | Controle da zona associada ao conector físico | Zona vazia exige quantidade de LEDs conhecida; não é detecção automática de bomba |
| Controladora USB 0CF2:A106 | Backend experimental preservado, restrito ao descritor HID conhecido | Grupos de cor, portas lógicas específicas; não usar em controladoras diferentes |
| Memórias e periféricos | Expostos pelo OpenRGB quando possuem modo utilizável | A confirmação física depende do modelo; não existe garantia universal |
| Demonstração | Sete componentes fictícios, sem hardware | Não valida protocolo, permissões nem resultado físico |

Há preferências de Static para modelos que apresentaram limitações durante o desenvolvimento. Direct/ARGB depende das capacidades anunciadas. Alguns controladores compartilham um modo entre todas as suas zonas.

Não mantenha dois programas escrevendo simultaneamente no mesmo dispositivo. Se o motor desconectar, a fila daquele backend é interrompida e os vínculos são reconstruídos na próxima sessão. Não são repetidos automaticamente comandos de iluminação que falharam.

Para ampliar compatibilidade, abra uma issue usando o formulário, com fabricante/modelo, versão do OpenRGB e resultado observado. Um teste simulado aprovado não deve ser descrito como suporte físico confirmado.
