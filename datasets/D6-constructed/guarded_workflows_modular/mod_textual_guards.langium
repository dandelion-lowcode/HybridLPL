grammar guarded_workflows_modular_mod_textual_guards
Guard returns Guard: 'guard' activity=[Activity:STRING] '->' varRef=[Variable:ID] '>' threshold=INT ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
