grammar MerlinEx_Graph_txt_m_NAttributed_or_m_EAttributed
Attribute returns Attribute: 'attribute' name=ID '{' ('value' value=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
