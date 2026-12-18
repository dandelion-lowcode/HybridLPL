grammar MerlinA_ProcessModelling_txt_simpleMerge_next
SimpleMerge_next returns SimpleMerge: 'ActivityNode' name=ID 'merge' ('->' next+=[Node:ID] (',' next+=[Node:ID])*)? ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"|'(\\.|[^'\\])*'/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
