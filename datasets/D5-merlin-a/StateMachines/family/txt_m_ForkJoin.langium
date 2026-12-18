grammar MerlinA_StateMachines_txt_m_ForkJoin
Fork returns Fork: 'fork' name=ID '{' '}';
Join returns Join: 'join' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
