# ─── VPC & Subnet Architecture (Public / Private / Database) ───

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name                                                          = "cloudvault-${var.environment}-vpc"
    "kubernetes.io/cluster/cloudvault-${var.environment}-cluster" = var.enable_eks ? "shared" : null
  }
}

# Internet Gateway for public subnets
resource "aws_internet_gateway" "gw" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "cloudvault-${var.environment}-igw"
  }
}

# Public Subnets (for EC2 Backend / CloudFront Origin or EKS ALB)
resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 4, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name                     = "cloudvault-public-${count.index + 1}"
    "kubernetes.io/role/elb" = var.enable_eks ? "1" : null
  }
}

# Database Subnets (isolated across 2 AZs for Amazon RDS PostgreSQL)
resource "aws_subnet" "database" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 4)
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "cloudvault-database-${count.index + 1}"
  }
}

# Public Route Table
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.gw.id
  }

  tags = {
    Name = "cloudvault-public-rt"
  }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# ─── Optional Private Subnets & NAT Gateway (Only when enable_eks = true) ───

resource "aws_eip" "nat" {
  count  = var.enable_eks ? 1 : 0
  domain = "vpc"
  tags = {
    Name = "cloudvault-${var.environment}-nat-eip"
  }
}

resource "aws_subnet" "private" {
  count             = var.enable_eks ? 2 : 0
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 2)
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name                                                          = "cloudvault-private-${count.index + 1}"
    "kubernetes.io/role/internal-elb"                             = "1"
    "kubernetes.io/cluster/cloudvault-${var.environment}-cluster" = "shared"
  }
}

resource "aws_nat_gateway" "nat" {
  count         = var.enable_eks ? 1 : 0
  allocation_id = aws_eip.nat[0].id
  subnet_id     = aws_subnet.public[0].id

  tags = {
    Name = "cloudvault-${var.environment}-nat"
  }
  depends_on = [aws_internet_gateway.gw]
}

resource "aws_route_table" "private" {
  count  = var.enable_eks ? 1 : 0
  vpc_id = aws_vpc.main.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.nat[0].id
  }

  tags = {
    Name = "cloudvault-private-rt"
  }
}

resource "aws_route_table_association" "private" {
  count          = var.enable_eks ? 2 : 0
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private[0].id
}
