grammar MerlinTSE_Automata_txt_m_Hierarchical_m_Initial
HierarchicalState_m_Initial returns HierarchicalState: 'hierarchicalState_m_Initial' name=ID '{' ('isInitial' isInitial=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
