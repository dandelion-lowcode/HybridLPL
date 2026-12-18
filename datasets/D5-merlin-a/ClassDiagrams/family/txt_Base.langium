grammar MerlinA_ClassDiagrams_txt_Base
ClassDiagram returns ClassDiagram: 'classDiagram' '{' '}';
Class returns Class: 'class' name=ID '{' ('isAbstract' isAbstract=BOOLEAN)? '}';
Attribute returns Attribute: 'attribute' name=ID '{' ('type' type=STRING)? '}';
Role returns Role: 'role' name=ID '{' ('playedBy' playedBy=[Class:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
