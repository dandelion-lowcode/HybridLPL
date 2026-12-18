grammar MerlinA_Metamodelling_txt_Base
ModellingSystem returns ModellingSystem: 'modellingSystem' name=ID '{' '}';
Model returns Model: 'model' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? '}';
Clabject returns Clabject: 'clabject' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? ('parents' parents+=[Clabject:ID] (',' parents+=[Clabject:ID])*)? '}';
Attribute returns Attribute: 'attribute' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? ('type' type=STRING)? ('value' value=STRING)? '}';
Association returns Association: 'association' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? '}';
Role returns Role: 'role' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? ('playedBy' playedBy=[Clabject:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
