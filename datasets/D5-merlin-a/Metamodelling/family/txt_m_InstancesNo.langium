grammar MerlinA_Metamodelling_txt_m_InstancesNo
Model_m_InstancesNo returns Model: 'model_m_InstancesNo' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT '}';
Clabject_m_InstancesNo returns Clabject: 'clabject_m_InstancesNo' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT ('parents' parents+=[Clabject:ID] (',' parents+=[Clabject:ID])*)? '}';
Attribute_m_InstancesNo returns Attribute: 'attribute_m_InstancesNo' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT ('type' type=STRING)? ('value' value=STRING)? '}';
Association_m_InstancesNo returns Association: 'association_m_InstancesNo' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT '}';
Role_m_InstancesNo returns Role: 'role_m_InstancesNo' name=ID '{' ('conformsTo' conformsTo+=[ClassifiedElement:ID] (',' conformsTo+=[ClassifiedElement:ID])*)? ('instances' instances+=[ClassifiedElement:ID] (',' instances+=[ClassifiedElement:ID])*)? 'instancesMin' instancesMin=INT 'instancesMax' instancesMax=INT ('playedBy' playedBy=[Clabject:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
