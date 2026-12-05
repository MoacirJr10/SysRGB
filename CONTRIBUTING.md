# Como contribuir

1. Abra uma issue para discutir mudanças grandes ou novos protocolos.
2. Faça um fork e uma branch curta para sua alteração.
3. Execute a demonstração e os testes sem hardware antes de enviar o PR.
4. Descreva problema, comportamento esperado, alteração e testes. Para hardware, informe somente fabricante/modelo, IDs públicos VID:PID e capacidades; nunca serial ou inventário bruto.
5. Aguarde revisão e merge. Apenas mudanças integradas à branch `main` chegam pelo atualizador oficial.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

## Privacidade nos commits

Ative **Keep my email addresses private** nas configurações de e-mail do GitHub e configure seu endereço `noreply` antes de criar commits. Não copie configurações Git de outra pessoa. O repositório inicial usa autoria genérica para não expor nome/e-mail privado.

Não versione `.venv`, perfis pessoais, logs, dumps de memória, credenciais, inventários reais, screenshots com nome de usuário, nomes de máquinas, caminhos de pasta pessoal ou endereços da rede local. Os exemplos devem usar dados fictícios. O guard de publicação e o CI verificam arquivos rastreados e padrões conhecidos; uma revisão humana continua necessária.

## Compatibilidade e segurança do hardware

- Mantenha descoberta separada do envio de cores. Não aplique efeitos automaticamente ao abrir a interface.
- Não transforme um driver específico em driver genérico removendo as verificações de descritor/identidade.
- Adicione testes com dispositivos simulados para cada mudança de protocolo ou recuperação.
- Não escreva PWM, curva de refrigeração, tensão ou firmware neste projeto de iluminação.
- Informe claramente se houve teste físico; descoberta e comando enviado não comprovam resposta dos LEDs.

Ao contribuir, você disponibiliza sua contribuição sob GPL-3.0-only, a licença do projeto.
