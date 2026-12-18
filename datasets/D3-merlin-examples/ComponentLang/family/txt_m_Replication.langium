grammar MerlinEx_ComponentLang_txt_m_Replication
Component_m_Replication returns Component: 'component_m_Replication' name=ID '{' ('replicationCondition' replicationCondition=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
