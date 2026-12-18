grammar MerlinTSE_RoleBasedModelling_txt_Base
Model returns Model: 'model' '{' '}';
RigidType returns RigidType: 'rigidType' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? ('relations' relations+=[Relation:ID] (',' relations+=[Relation:ID])*)? '}';
Group returns Group: 'group' name=ID '{' ('relations' relations+=[Relation:ID] (',' relations+=[Relation:ID])*)? '}';
Parameter returns Parameter: 'parameter' name=ID '{' 'type' type=[Type:ID] '}';
Operation returns Operation: 'operation' name=ID '{' 'type' type=[Type:ID] ('params' params+=[Parameter:ID] (',' params+=[Parameter:ID])*)? ('operation' operation=STRING)? '}';
Attribute returns Attribute: 'attribute' name=ID '{' 'type' type=[Type:ID] '}';
Type returns Type: 'type' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? '}';
NaturalType returns NaturalType: 'naturalType' name=ID '{' ('incoming' incoming+=[Relation:ID] (',' incoming+=[Relation:ID])*)? ('outgoing' outgoing+=[Relation:ID] (',' outgoing+=[Relation:ID])*)? ('relations' relations+=[Relation:ID] (',' relations+=[Relation:ID])*)? '}';
Fulfillment returns Fulfillment: 'fulfillment' name=ID '{' 'filled' filled=[AbstractRole:ID] '}';
Inheritance returns Inheritance: 'inheritance' name=ID '{' '}';
NaturalInheritance returns NaturalInheritance: 'naturalInheritance' name=ID '{' 'super' super=[NaturalType:ID] 'sub' sub=[NaturalType:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
