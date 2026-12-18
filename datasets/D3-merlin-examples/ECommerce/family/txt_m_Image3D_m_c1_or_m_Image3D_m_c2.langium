grammar MerlinEx_ECommerce_txt_m_Image3D_m_c1_or_m_Image3D_m_c2
Product_m_Image3D returns Product: 'product_m_Image3D' name=ID '{' 'price' price=NUMBER ('image3d' image3d+=[Image3D:ID] (',' image3d+=[Image3D:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
