grammar MerlinA_Metamodelling_txt_m_InstancesNo_m_AbstractClassifiers
Clabject_m_InstancesNo_m_AbstractClassifiers returns Clabject: 'clabject_m_InstancesNo_m_AbstractClassifiers' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT ('parents' parents+=[Clabject:ID] (',' parents+=[Clabject:ID])*)? 'isAbstract' isAbstract=BOOLEAN '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
