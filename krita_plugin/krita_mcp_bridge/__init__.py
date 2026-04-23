from krita import DockWidgetFactory, DockWidgetFactoryBase, Krita

from .chat_docker import ChatDocker
from .krita_mcp_bridge import KritaMCPBridge

Krita.instance().addDockWidgetFactory(
    DockWidgetFactory("krita_mcp_chat_docker", DockWidgetFactoryBase.DockRight, ChatDocker)
)
