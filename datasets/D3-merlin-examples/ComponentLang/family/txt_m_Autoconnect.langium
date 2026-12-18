grammar MerlinEx_ComponentLang_txt_m_Autoconnect
Component_m_Autoconnect returns Component: 'component_m_Autoconnect' name=ID '{' ('innerAutoconnectStatements' innerAutoconnectStatements=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
