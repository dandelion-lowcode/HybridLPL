grammar MerlinEx_ComponentLang_txt_m_Encryption
EncryptedPort returns EncryptedPort: 'encryptedPort' name=ID '{' ('type' type=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
