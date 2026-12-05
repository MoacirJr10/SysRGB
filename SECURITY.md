# Segurança e privacidade

Não publique tokens, e-mails privados, IPs locais, seriais ou logs brutos em issues. Use o diagnóstico reduzido e revise o texto antes de compartilhar.

Para uma vulnerabilidade com dados sensíveis, use a aba Security do GitHub e **Report a vulnerability**, quando disponível. Uma issue pública pode descrever o impacto de forma geral sem incluir credenciais, detalhes privados ou comandos que acionem hardware de terceiros.

Versão pública em manutenção: a última release 0.x. Não há SLA nem garantia de compatibilidade física universal. Não rode a interface como root. Regras udev e módulos do sistema devem seguir a documentação dos respectivos projetos.

Os testes de CI usam simulações; não acionam hardware. O atualizador é explícito, verifica o remote e não sobrescreve alterações locais. Código de forks deve ser revisado antes de execução.
