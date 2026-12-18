grammar MerlinEx_ComponentLang_txt_m_StructuredTextBehaviour
StructuredTextBeh returns StructuredTextBeh: 'structuredTextBeh' '{' ('behaviour' behaviour=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
