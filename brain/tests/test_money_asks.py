"""His Pixel test, 30 Nov: "Sapna Heda ko ek rupaya bhejna hai" was not heard as a payment. Google's Hindi speech
recognition writes amounts as "₹1", and he may speak Hinglish."""
import unittest
from brain import task

class MoneyAsks(unittest.TestCase):
    def test_rupee_sign_and_hinglish_are_payments(self):
        for a in ["सपना हेडा को ₹1 भेजना है", "सपना को ₹ 100 भेज दो", "Sapna Heda ko ek rupaya bhejna hai",
                  "sapna heda ko ek rupya bhejna hai", "Sapna ko 1 rupee bhejna hai", "sapna ko 50 rs bhejo",
                  "रमेश को 100 रुपये भेजने हैं"]:
            with self.subTest(a=a):
                self.assertEqual(task.task_from_ask(a), "upi")
    def test_no_send_word_is_not_a_payment(self):
        for a in ["₹1 का क्या मतलब है", "mera balance ₹500 hai"]:
            with self.subTest(a=a):
                self.assertNotEqual(task.task_from_ask(a), "upi")

if __name__ == "__main__":
    unittest.main()
