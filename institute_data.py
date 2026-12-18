# institute_data.py
# Dữ liệu chuẩn hóa cho Cổng thông tin Viện Vật lý (IOP - VAST), hỗ trợ song ngữ VIE/ENG.

INSTITUTE_DATA = {
    "name": {
        "vie": "Viện Vật lý",
        "eng": "Institute of Physics (IOP)"
    },
    "parent": {
        "vie": "Viện Hàn lâm Khoa học và Công nghệ Việt Nam (VAST)",
        "eng": "Vietnam Academy of Science and Technology (VAST)"
    },
    "motto": {
        "vie": "Nghiên cứu cơ bản, phát triển công nghệ và đào tạo nguồn nhân lực có trình độ cao trong lĩnh vực vật lý và các lĩnh vực khoa học và công nghệ có liên quan theo quy định của pháp luật.",
        "eng": "Basic research, technology development, and high-quality human resource training in the field of physics and related science and technology according to legal regulations."
    },
    "office": {
        "address": "Số 10 Đào Tấn, Giảng Võ, Hà Nội",
        "phone": "(+84 24) 38347953",
        "fax": "(+84 24) 37669050",
        "email": "office@iop.vast.vn",
        "website": "http://www.iop.vast.vn",
        "working_hours": "08h30 - 17h00, từ thứ Hai đến thứ Sáu"
    },
    "leadership": [
        {
            "name": "PGS. TS. Đinh Văn Trung",
            "title": {"vie": "Viện trưởng", "eng": "Director"},
            "profile_key": ""
        },
        {
            "name": "PGS. TS. Nguyễn Thanh Bình",
            "title": {"vie": "Phó Viện trưởng", "eng": "Deputy Director"},
            "profile_key": ""
        },
        {
            "name": "TS. Đỗ Hoàng Tùng",
            "title": {"vie": "Phó Viện trưởng", "eng": "Deputy Director"},
            "profile_key": ""
        }
    ],
    "stats": {
        "total_staff": 106,
        "professors_assocs": 15,
        "phds": 44,
        "masters": 32,
        "prev_year_publications": 0
    },
    "centers_and_departments": [
        {
            "id": "phong_quan_ly_tong_hop",
            "name": {"vie": "Phòng Quản lý Tổng hợp", "eng": "General Management Office"},
            "desc": {
                "vie": "Quản lý hành chính tổng hợp của Viện.",
                "eng": "General administrative management of the Institute."
            },
            "head": ""
        },
        {
            "id": "pt_ly_thuyet",
            "name": {"vie": "Trung tâm Vật lý lý thuyết", "eng": "Department of Theoretical Physics"},
            "desc": {
                "vie": "Nghiên cứu lý thuyết vật lý cơ bản.",
                "eng": "Research in theoretical physics."
            },
            "head": ""
        },
        {
            "id": "pt_dien_tu_luong_tu",
            "name": {"vie": "Trung tâm Điện tử học lượng tử", "eng": "Department of Quantum Electronics"},
            "desc": {
                "vie": "Vật lý điện tử học lượng tử; vật lý và công nghệ quang tử, laser.",
                "eng": "Quantum electronics physics; quantum technology and laser physics."
            },
            "head": ""
        },
        {
            "id": "pt_hut_hoc",
            "name": {"vie": "Trung tâm Vật lý Hạt nhân", "eng": "Department of Nuclear Physics"},
            "desc": {
                "vie": "Vật lý và kỹ thuật hạt nhân.",
                "eng": "Nuclear physics and nuclear engineering."
            },
            "head": ""
        },
        {
            "id": "pt_ly_thuyet_tinh_toan",
            "name": {"vie": "Trung tâm Vật lý Tính toán", "eng": "Department of Theoretical and Computational Physics"},
            "desc": {
                "vie": "Vật lý tính toán, mô phỏng và mô hình hóa.",
                "eng": "Computational physics, simulation and modeling."
            },
            "head": ""
        },
        {
            "id": "pt_ky_thuat_moitruong",
            "name": {"vie": "Trung tâm Vật lý Kỹ thuật và Công nghệ môi trường", "eng": "Department of Engineering Physics and Environmental Technology"},
            "desc": {
                "vie": "Vật lý kỹ thuật và công nghệ môi trường.",
                "eng": "Engineering physics and environmental technology."
            },
            "head": ""
        },
        {
            "id": "pt_ung_dung_thiet_bi",
            "name": {"vie": "Trung tâm Vật lý ứng dụng và thiết bị khoa học", "eng": "Department of Applied Physics and Scientific Instrumentation"},
            "desc": {
                "vie": "Vật lý linh kiện và thiết bị khoa học.",
                "eng": "Physics of components and scientific instruments."
            },
            "head": ""
        },
        {
            "id": "phong_tu_dong_hoa",
            "name": {"vie": "Phòng Tự động hóa các thí nghiệm vật lý", "eng": "Laboratory for Automation of Physics Experiments"},
            "desc": {
                "vie": "Tự động hóa các thí nghiệm vật lý.",
                "eng": "Automation of physics experiments."
            },
            "head": ""
        },
        {
            "id": "tt_quoc_te_unesco",
            "name": {"vie": "Trung tâm Vật lý Quốc tế (do UNESCO công nhận và bảo trợ)", "eng": "International Physics Centre (under UNESCO)"},
            "desc": {
                "vie": "Trung tâm Vật lý Quốc tế do UNESCO công nhận và bảo trợ.",
                "eng": "International Physics Centre recognized and sponsored by UNESCO."
            },
            "head": ""
        }
    ],
    "strong_research_groups": [
        {
            "name": {"vie": "Vật lý hạt cơ bản và vũ trụ học", "eng": "Elementary particle physics and cosmology"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý hạt cơ bản và vũ trụ học.", "eng": "Research in elementary particle physics and cosmology."}
        },
        {
            "name": {"vie": "Vật lý toán và năng lượng cao", "eng": "Mathematical physics and high energy physics"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý toán và năng lượng cao.", "eng": "Research in mathematical physics and high energy physics."}
        },
        {
            "name": {"vie": "Vật lý các môi trường đậm đặc và vật liệu tiên tiến", "eng": "Physics of condensed matter and advanced materials"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý các môi trường đậm đặc và vật liệu tiên tiến.", "eng": "Research in condensed matter physics and advanced materials."}
        },
        {
            "name": {"vie": "Vật lý tính toán, mô phỏng và mô hình hóa", "eng": "Computational physics, simulation and modeling"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý tính toán, mô phỏng và mô hình hóa.", "eng": "Research in computational physics, simulation and modeling."}
        },
        {
            "name": {"vie": "Thông tin lượng tử và tính toán lượng tử", "eng": "Quantum information and quantum computing"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu thông tin lượng tử và tính toán lượng tử.", "eng": "Research in quantum information and quantum computing."}
        },
        {
            "name": {"vie": "Vật lý và kỹ thuật hạt nhân", "eng": "Nuclear physics and nuclear engineering"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý và kỹ thuật hạt nhân.", "eng": "Research in nuclear physics and nuclear engineering."}
        },
        {
            "name": {"vie": "Vật lý điện tử học lượng tử", "eng": "Quantum electronics physics"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý điện tử học lượng tử.", "eng": "Research in quantum electronics physics."}
        },
        {
            "name": {"vie": "Vật lý và công nghệ quang tử và laser", "eng": "Quantum technology and laser physics"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý và công nghệ quang tử và laser.", "eng": "Research in quantum technology and laser physics."}
        },
        {
            "name": {"vie": "Vật lý điện tử và siêu vi điện tử", "eng": "Electronics and microelectronics"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý điện tử và siêu vi điện tử.", "eng": "Research in electronics and microelectronics."}
        },
        {
            "name": {"vie": "Vật lý linh kiện và thiết bị khoa học", "eng": "Physics of components and scientific instruments"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý linh kiện và thiết bị khoa học.", "eng": "Research in physics of components and scientific instruments."}
        },
        {
            "name": {"vie": "Vật lý và công nghệ viễn thám và thiên văn", "eng": "Physics and technology of remote sensing and astronomy"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý và công nghệ viễn thám và thiên văn.", "eng": "Research in physics and technology of remote sensing and astronomy."}
        },
        {
            "name": {"vie": "Vật lý và công nghệ môi trường", "eng": "Physics and technology of environment"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý và công nghệ môi trường.", "eng": "Research in physics and technology of environment."}
        },
        {
            "name": {"vie": "Vật lý kỹ thuật và tự động hóa trong vật lý", "eng": "Engineering physics and automation in physics"},
            "lead": "",
            "focus": {"vie": "Nghiên cứu vật lý kỹ thuật và tự động hóa trong vật lý.", "eng": "Research in engineering physics and automation in physics."}
        }
    ],
    "activities": [
        {
            "date": "01/03/2023",
            "title": {"vie": "Quyết định số 273/QĐ-VHL về Quy chế tổ chức và hoạt động Viện Vật lý", "eng": "Decision No. 273/QĐ-VHL on Organization and Operation Regulation of Institute of Physics"},
            "category": "Chính sách",
            "desc": {"vie": "Viện hoạt động theo Quy chế tổ chức và hoạt động ban hành kèm theo Quyết định số 273/QĐ-VHL ngày 01/3/2023.", "eng": "The Institute operates under the Organization and Operation Regulation issued with Decision No. 273/QĐ-VHL dated 01/03/2023."}
        },
        {
            "date": "2013",
            "title": {"vie": "Chuyển đổi thành Viện Vật lý trực thuộc Viện Hàn lâm Khoa học và Công nghệ Việt Nam (VAST)", "eng": "Transformation into Institute of Physics under Vietnam Academy of Science and Technology (VAST)"},
            "category": "Sự kiện",
            "desc": {"vie": "Viện Vật lý chuyển đổi thành thành viên trực thuộc Viện Hàn lâm Khoa học và Công nghệ Việt Nam (VAST) từ năm 2013.", "eng": "The Institute of Physics became a member of Vietnam Academy of Science and Technology (VAST) from 2013."}
        }
    ]
}
