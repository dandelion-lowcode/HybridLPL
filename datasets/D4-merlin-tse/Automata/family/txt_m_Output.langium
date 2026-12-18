grammar MerlinTSE_Automata_txt_m_Output
Transition_m_Output returns Transition: 'transition_m_Output' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'output' output=[Symbol:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
