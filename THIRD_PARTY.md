# Componentes externos

- **OpenRGB-Python**, GPL-3.0: https://github.com/jath03/openrgb-python . Dependência instalada por pip, usada como cliente do SDK local. Não há cópia vendorizada do pacote neste repositório.
- **OpenRGB**, GPL-2.0: https://openrgb.org/ . Executável externo obtido pelo usuário, não incluído nos releases SysRGB. A comunicação usa seu SDK TCP em loopback.
- **Python / Tkinter**, licenças dos respectivos projetos: https://www.python.org/ e https://www.tcl.tk/ . O sistema precisa disponibilizar o runtime e a biblioteca gráfica.

Marcas, nomes e IDs públicos de dispositivos são usados para identificação técnica. Não há afiliação ou endosso dos fabricantes. O driver HID experimental contém verificações e comandos específicos; não constitui firmware nem driver genérico para outros dispositivos.
