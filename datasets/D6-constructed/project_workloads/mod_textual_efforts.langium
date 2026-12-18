grammar project_workloads_mod_textual_efforts
Effort returns Effort: 'effort' task=[Task:ID] '->' person=[Person:ID] ':' months=INT ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
