grammar CaponePL_Automata_txt_Final_Hierarchical
HierarchicalState_Final returns HierarchicalState: 'hierarchicalState_Final' name=ID '{' ('isFinal' isFinal=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
