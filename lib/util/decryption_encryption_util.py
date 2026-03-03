# import base64
# import hashlib
# import traceback
# import json
# from loguru import logger
#
# # from cryptography.hazmat.backends import default_backend
# # from cryptography.hazmat.primitives import padding
# # from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
#
#
# class CryptoUtil:
#     # 初始化向量
#     _INIT_VECTOR = b'\xcb\x53\x03\x0f\xe0\x79\x9d\xdc\x80\xa9\x83\xf1\x03\xb6\x59\x83'
#
#     # 加密算法参数
#     ALG_STRING = "AES"
#     ALG_STRING_CIPHER = "AES/CBC/PKCS7Padding"
#
#     @staticmethod
#     def _gen_key(password):
#         md5 = hashlib.md5()
#         md5.update(password.encode('utf-8'))
#         return md5.digest()
#
#     @staticmethod
#     def encrypt(bytes_data, password):
#         """加密字节"""
#         key = CryptoUtil._gen_key(password)
#         iv = CryptoUtil._INIT_VECTOR
#         cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
#         encryptor = cipher.encryptor()
#         padder = padding.PKCS7(algorithms.AES.block_size).padder()
#         padded_data = padder.update(bytes_data) + padder.finalize()
#         encrypted_data = encryptor.update(padded_data) + encryptor.finalize()
#         return encrypted_data
#
#     @staticmethod
#     def decrypt(bytes_data, password):
#         """加密字节"""
#         key = CryptoUtil._gen_key(password)
#         iv = CryptoUtil._INIT_VECTOR
#         cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
#         decryptor = cipher.decryptor()
#         unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
#         padded_data = decryptor.update(bytes_data) + decryptor.finalize()
#         return unpadder.update(padded_data) + unpadder.finalize()
#
#     @staticmethod
#     def encrypt_string(str_data, password):
#         """加密字符串"""
#         try:
#             bytes_data = str_data.encode("utf-8")
#             encrypted_data = CryptoUtil.encrypt(bytes_data, password)
#             return base64.b64encode(encrypted_data).decode("utf-8")
#         except Exception as e:
#             traceback.print_exc()
#
#     @staticmethod
#     def decrypt_string(str_data, password):
#         """解密字符串"""
#         try:
#             encrypted_data = base64.b64decode(str_data)
#             decrypted_data = CryptoUtil.decrypt(encrypted_data, password)
#             return decrypted_data.decode("utf-8")
#         except Exception as e:
#             traceback.print_exc()
#         # logger.error(f"Decrypt string failed: {e}")
#
#     @staticmethod
#     def encrypt_file(file_path: str, password: str) -> bool:
#         """加密文件"""
#         try:
#             # 读取文件
#             with open(file_path, 'r', encoding='utf-8') as f:
#                 content = f.read()
#
#             # 加密并写回
#             encrypted = CryptoUtil.encrypt_string(content, password)
#             if not encrypted:
#                 return False
#
#             with open(file_path, 'w', encoding='utf-8', newline="\n") as f:
#                 f.write(encrypted)
#                 print(f"file {file_path} has been encrypted successfully")
#         except Exception as e:
#             traceback.print_exc()
#
#     @staticmethod
#     def decrypt_file(file_path: str, password: str) -> bool:
#         """解密文件"""
#         try:
#             # 读取文件
#             with open(file_path, 'r', encoding='utf-8') as f:
#                 content = f.read()
#             # 解密并写回
#             decrypted = CryptoUtil.decrypt_string(content, password)
#             if not decrypted:
#                 return False
#             with open(file_path, 'w', encoding='utf-8', newline="\n") as f:
#                 f.write(decrypted)
#                 print(f"file {file_path} has been decrypted successfully")
#         except Exception as e:
#             traceback.print_exc()
#
#     @staticmethod
#     def is_valid_base64(file_path: str) -> bool:
#         with open(file_path, 'r', encoding='utf-8') as f:
#             content = f.read()
#             try:
#                 base64.b64decode(content)
#                 return True
#             except Exception:
#                 return False
#
#     @staticmethod
#     def is_valid_char(content: str) -> bool:
#         try:
#             base64.b64decode(content)
#             return True
#         except Exception:
#             return False
#
#     @staticmethod
#     def process_json(data, password):
#         """处理 JSON 数据，解密 prompt 字段（如果加密）"""
#         new_data = []
#         for item in data:
#             prompt = item['prompt']
#             is_encoded = CryptoUtil.is_valid_char(prompt)
#             if is_encoded:
#                 item['prompt'] = CryptoUtil.decrypt_string(prompt, password)
#             new_data.append(item)
#         return new_data
#
#     if __name__ == "__main__":
#         password = "ai-eva-V5"
#         crypt_util = CryptoUtil()
#         if CryptoUtil.is_valid_base64("C:\\Users\\admin\\Downloads\\question.json"):
#             password = "ai-eva-V5"
#             CryptoUtil.decrypt_file("C:\\Users\\admin\\Downloads\\question.json", password)
#         with open("C:\\Users\\admin\\Downloads\\question.json", 'r', encoding='utf-8') as file:
#             data = json.load(file)
#         print(data)
#         # with open("C:\\Users\\admin\\Desktop\\a.txt", "r") as file:
#         #     file_content = file.read()
#         #     if crypt_util.is_valid_base64(file_content):
#         #         print("可以解密")
#         #     else:
#         #         print("不可以解密")
#         # crypt_util.encrypt_file("C:\\Users\\admin\\Desktop\\试题库_测试用例精选_202503030959186.json", password)
#         # crypt_util.decrypt_file("C:\\Users\\admin\\Desktop\\a.txt", password)
#
